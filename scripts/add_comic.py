#!/usr/bin/env python3
"""Add (or repair) a Thrak & Timmy comic issue.

The browser page keeps its episode list in a hard-coded ``EPISODES`` array in
``comic/index.html``. This script appends a new entry, normalises the full-size
art to ``images/comic/tnt_NNN.webp``, generates the thumbnail in
``images/comic/thumbs/`` and keeps the static page counter in sync.

Examples::

    # Add a new issue from an uploaded/converted image
    python3 scripts/add_comic.py --title "The Treaty of Pudding" \\
        --image images/comic/tnt_011.webp

    # Rebuild only the thumbnail for an existing issue (e.g. a missing thumb)
    python3 scripts/add_comic.py --number 11

    # Add the next issue using a file already named tnt_NNN.* in images/comic
    python3 scripts/add_comic.py --title "A New Episode"
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
COMIC_DIR = ROOT / "images" / "comic"
THUMB_DIR = COMIC_DIR / "thumbs"
INDEX = ROOT / "comic" / "index.html"

IMAGE_EXTS = (".webp", ".png", ".jpg", ".jpeg")
THUMB_WIDTH = 480
FULL_QUALITY = 82
THUMB_QUALITY = 80

EPISODES_RE = re.compile(
    r"(?P<head>var EPISODES = \[\n)(?P<body>.*?)(?P<tail>\n\s*\];)", re.S
)
ENTRY_RE = re.compile(
    r"\{\s*title:\s*'(?P<title>(?:[^'\\]|\\.)*)'"
    r"(?:\s*,\s*src:\s*'(?P<src>(?:[^'\\]|\\.)*)')?\s*\}"
)
COUNTER_RE = re.compile(r'(<span id="comicCounter">)1 / \d+(</span>)')


class ComicError(Exception):
    pass


def js_unescape(value: str) -> str:
    escapes = {"n": "\n", "r": "\r", "t": "\t"}
    return re.sub(r"\\(.)", lambda m: escapes.get(m.group(1), m.group(1)), value)


def js_escape(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("'", "\\'")
        .replace("\n", "\\n")
        .replace("\r", "\\r")
    )


def read_index() -> str:
    if not INDEX.exists():
        raise ComicError(f"Comic page not found: {INDEX}")
    return INDEX.read_text(encoding="utf-8")


def parse_episodes(html: str) -> list[dict[str, str]]:
    block = EPISODES_RE.search(html)
    if not block:
        raise ComicError("Could not find the EPISODES array in comic/index.html")
    episodes = []
    for match in ENTRY_RE.finditer(block.group("body")):
        entry = {"title": js_unescape(match.group("title"))}
        if match.group("src"):
            entry["src"] = js_unescape(match.group("src"))
        episodes.append(entry)
    if not episodes:
        raise ComicError("The EPISODES array is empty; refusing to edit it")
    return episodes


def render_episodes(episodes: list[dict[str, str]]) -> str:
    lines = []
    for i, ep in enumerate(episodes):
        src = f", src: '{js_escape(ep['src'])}'" if ep.get("src") else ""
        comma = "," if i < len(episodes) - 1 else ""
        lines.append(
            f"        {{ title: '{js_escape(ep['title'])}'{src} }}{comma}"
        )
    return "\n".join(lines)


def update_html(html: str, episodes: list[dict[str, str]]) -> str:
    block = EPISODES_RE.search(html)
    if not block:
        raise ComicError("Could not find the EPISODES array in comic/index.html")
    html = (
        html[: block.start("body")]
        + render_episodes(episodes)
        + html[block.end("body") :]
    )
    html, count = COUNTER_RE.subn(
        rf"\g<1>1 / {len(episodes)}\g<2>", html, count=1
    )
    if count != 1:
        raise ComicError(
            'Could not find <span id="comicCounter"> to update the issue count'
        )
    return html


def find_existing_source(number: int, episode: dict[str, str] | None) -> Path | None:
    if episode and episode.get("src"):
        candidate = COMIC_DIR / episode["src"]
        if candidate.exists():
            return candidate
    for ext in IMAGE_EXTS:
        candidate = COMIC_DIR / f"tnt_{number:03d}{ext}"
        if candidate.exists():
            return candidate
    return None


def load_image(path: Path) -> Image.Image:
    try:
        with Image.open(path) as image:
            image = ImageOps.exif_transpose(image)
            return image.convert("RGB")
    except OSError as exc:
        raise ComicError(f"Could not read image {path}: {exc}") from exc


def save_webp(image: Image.Image, destination: Path, quality: int, dry_run: bool) -> None:
    if dry_run:
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    image.save(destination, "WEBP", quality=quality, method=6)


def make_thumbnail(source: Path, destination: Path, width: int, dry_run: bool) -> None:
    image = load_image(source)
    if image.width > width:
        height = max(1, round(image.height * width / image.width))
        image = image.resize((width, height), Image.Resampling.LANCZOS)
    save_webp(image, destination, THUMB_QUALITY, dry_run)


def normalize_full_image(source: Path, destination: Path, dry_run: bool) -> None:
    """Ensure the page's canonical tnt_NNN.webp exists for *source*."""
    if source.resolve() == destination.resolve():
        return
    if source.suffix.lower() == ".webp":
        if not dry_run:
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, destination)
        return
    image = load_image(source)
    save_webp(image, destination, FULL_QUALITY, dry_run)


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Add or repair a Thrak & Timmy comic issue."
    )
    parser.add_argument(
        "--title",
        help="Episode title. Required for a new issue; optional when repairing "
        "an existing issue.",
    )
    parser.add_argument(
        "--image",
        help="Source image to add. Defaults to images/comic/tnt_NNN.* (the next "
        "issue when --number is omitted).",
    )
    parser.add_argument(
        "--number",
        type=int,
        help="Issue number. Defaults to the next issue after the last one listed.",
    )
    parser.add_argument(
        "--thumb-width",
        type=int,
        default=THUMB_WIDTH,
        help=f"Thumbnail width in pixels (default: {THUMB_WIDTH}).",
    )
    parser.add_argument(
        "--quality",
        type=int,
        default=FULL_QUALITY,
        help=f"WebP quality for converted full-size art (default: {FULL_QUALITY}).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report what would happen without writing any files.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.thumb_width <= 0:
        raise ComicError("--thumb-width must be a positive number")

    html = read_index()
    episodes = parse_episodes(html)

    if args.number is None:
        number = len(episodes) + 1
    else:
        number = args.number
    if number < 1:
        raise ComicError("Issue number must be at least 1")
    if number > len(episodes) + 1:
        raise ComicError(
            f"Cannot add issue {number}: issues must be consecutive "
            f"(next is {len(episodes) + 1})"
        )

    is_new = number == len(episodes) + 1
    episode = None if is_new else episodes[number - 1]
    if is_new and not args.title:
        raise ComicError("--title is required when adding a new issue")

    canonical = COMIC_DIR / f"tnt_{number:03d}.webp"
    source: Path | None = None
    full_path: Path
    full_changed = False
    thumbnail_source: Path

    if args.image:
        source = Path(args.image).expanduser().resolve()
        if not source.is_file():
            raise ComicError(f"Image not found: {source}")
        normalize_full_image(source, canonical, args.dry_run)
        full_path = canonical
        full_changed = True
        # In a dry run the canonical webp has not been written yet.
        thumbnail_source = (
            source if args.dry_run and not canonical.exists() else canonical
        )
    else:
        existing = find_existing_source(number, episode)
        if existing is None:
            raise ComicError(
                f"No image found for issue {number}. Pass --image or place "
                f"images/comic/tnt_{number:03d}.webp (or .png/.jpg) in the repo."
            )
        if is_new and existing.resolve() != canonical.resolve():
            normalize_full_image(existing, canonical, args.dry_run)
            full_path = canonical
            full_changed = True
            thumbnail_source = (
                existing if args.dry_run and not canonical.exists() else canonical
            )
        else:
            full_path = existing
            thumbnail_source = existing

    thumb_path = THUMB_DIR / f"tnt_{number:03d}.webp"
    make_thumbnail(thumbnail_source, thumb_path, args.thumb_width, args.dry_run)

    if is_new:
        episodes.append({"title": args.title})
    elif args.title:
        episodes[number - 1]["title"] = args.title
    # If art was supplied, the page should use the canonical .webp name.
    if args.image and not is_new:
        episodes[number - 1].pop("src", None)
    elif is_new:
        episodes[number - 1].pop("src", None)

    new_html = update_html(html, episodes)

    if not args.dry_run:
        INDEX.write_text(new_html, encoding="utf-8")

    action = "Added" if is_new else "Updated"
    prefix = "[dry-run] " if args.dry_run else ""
    print(f"{prefix}{action} issue {number}: {episodes[number - 1]['title']}")
    if full_changed:
        print(f"  image: {canonical.relative_to(ROOT)}")
    elif full_path:
        print(f"  image: {full_path.relative_to(ROOT)} (unchanged)")
    print(f"  thumb: {thumb_path.relative_to(ROOT)}")
    print("  page:  comic/index.html")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ComicError as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)
