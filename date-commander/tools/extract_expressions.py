#!/usr/bin/env python3
"""Extract the eleven mood portraits from a character expression sheet.

Sheets follow the 4x3 layout produced by ``characters/generate_chars.py``:
eleven portrait panels in ``STANCES`` order plus a data card in the twelfth
(bottom-right) slot. Panels are located from their flat background colour, so
both Astrid-style sheets (label bar below the panel) and Mei-Ling-style sheets
(label plate inside the panel) work without per-sheet calibration.

Usage:
    python3 tools/extract_expressions.py characters/astrid_lindholm
    python3 tools/extract_expressions.py characters/astrid_lindholm --dry-run
    python3 tools/extract_expressions.py characters/astrid_lindholm --sheet my_sheet.webp --preview /tmp/preview.png

The sheet is auto-detected from the character folder. Extracted portraits are
written to ``<folder>/portraits/<mood>.png`` and ``character.json`` is updated
so the page uses them. Use ``--no-update-json`` / ``--keep-neutral`` to opt out.

Requires Pillow and numpy (``pip install pillow numpy``).
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
CHARACTERS_DIR = ROOT / "characters"

# The generator prompt's slot order, read left-to-right, top-to-bottom.
STANCES = [
    "neutral", "happy", "blushing", "sad",
    "annoyed", "surprised", "steady", "intrigued",
    "pulse", "hostile", "win",
]
SHEET_SUFFIXES = (".png", ".webp", ".jpg", ".jpeg")

# Panel area of the sheet, as fractions of width/height. The generator renders
# the 4x3 grid inside the technical frame with roughly these margins.
GRID_LEFT, GRID_RIGHT = 0.028, 0.972
GRID_TOP, GRID_BOTTOM = 0.075, 0.990


def find_sheet(folder: Path, explicit: str | None) -> Path:
    if explicit:
        path = Path(explicit)
        if not path.is_absolute():
            path = folder / path if not path.exists() else path
        if not path.exists():
            raise SystemExit(f"sheet not found: {path}")
        return path

    candidates = [
        path
        for path in folder.iterdir()
        if path.is_file() and path.suffix.lower() in SHEET_SUFFIXES
    ]
    if not candidates:
        raise SystemExit(
            f"no expression sheet found in {folder}. "
            "Drop a sheet there or pass --sheet PATH."
        )

    def rank(path: Path) -> tuple[int, float]:
        name = path.stem.lower()
        named = int(any(word in name for word in ("expression", "sheet", "stance")))
        return (named, path.stat().st_mtime)

    candidates.sort(key=rank, reverse=True)
    return candidates[0]


def load_image(path: Path) -> Image.Image:
    image = Image.open(path)
    return image.convert("RGB")


def detect_panels(image: Image.Image) -> tuple[list[dict], int, int]:
    """Return a panel bbox for each of the eleven stances.

    The bbox is derived from the flat, coloured background of each panel: faces
    and hair are textured, labels are dark, so both are excluded.
    """
    arr = np.asarray(image, dtype=np.float32)
    height, width, _ = arr.shape

    border = np.concatenate([
        arr[:15].reshape(-1, 3), arr[-15:].reshape(-1, 3),
        arr[:, :15].reshape(-1, 3), arr[:, -15:].reshape(-1, 3),
    ])
    ui_bg = np.median(border, axis=0)

    blurred = np.asarray(image.filter(ImageFilter.BoxBlur(4)), dtype=np.float32)
    flat = np.abs(arr - blurred).max(axis=2) < 7
    dist_ui = np.sqrt(((arr - ui_bg) ** 2).sum(axis=2))
    bright = arr.mean(axis=2)
    candidate = flat & (dist_ui > 40) & (bright > 55)

    cell_w = width * (GRID_RIGHT - GRID_LEFT) / 4
    cell_h = height * (GRID_BOTTOM - GRID_TOP) / 3

    boxes: list[dict] = []
    for index, mood in enumerate(STANCES):
        col, row = index % 4, index // 4
        x0 = int(width * GRID_LEFT + col * cell_w)
        y0 = int(height * GRID_TOP + row * cell_h)
        x1 = int(width * GRID_LEFT + (col + 1) * cell_w)
        y1 = int(height * GRID_TOP + (row + 1) * cell_h)

        cell = arr[y0:y1, x0:x1]
        cell_candidate = candidate[y0:y1, x0:x1]
        pixels = cell[cell_candidate]
        if len(pixels) < 500:
            raise SystemExit(f"could not read the {mood} panel; is this a 4x3 expression sheet?")

        quantised = (pixels // 16).astype(np.int32)
        keys = (quantised[:, 0] << 10) + (quantised[:, 1] << 5) + quantised[:, 2]
        values, counts = np.unique(keys, return_counts=True)
        dominant_key = values[counts.argmax()]
        dominant = pixels[keys == dominant_key].mean(axis=0)

        panel = cell_candidate & (np.sqrt(((cell - dominant) ** 2).sum(axis=2)) < 20)
        ys, xs = np.nonzero(panel)
        if len(xs) < 500:
            raise SystemExit(f"could not isolate the {mood} panel background")

        boxes.append({
            "mood": mood,
            "x0": x0 + int(xs.min()),
            "y0": y0 + int(ys.min()),
            "x1": x0 + int(xs.max()),
            "y1": y0 + int(ys.max()),
        })

    widths = [box["x1"] - box["x0"] for box in boxes]
    heights = [box["y1"] - box["y0"] for box in boxes]
    median_w = int(statistics.median(widths))
    median_h = int(statistics.median(heights))
    return boxes, median_w, median_h


def label_edge_top(crop: Image.Image) -> int | None:
    """Return the top row of a full-width label bar near the bottom, if any.

    Sheets that draw the mood label inside the panel (Cassian, Mei-Ling) leave a
    dark bar with a strong horizontal top edge. Portrait rows do not produce a
    continuous edge across most of the width, so a majority-column test is a
    reliable tell.
    """
    arr = np.asarray(crop.convert("RGB"), dtype=np.int16)
    diff = np.abs(np.diff(arr, axis=0)).mean(axis=2)
    fraction = (diff > 25).mean(axis=1)
    height = arr.shape[0]
    hits = [row + 1 for row, value in enumerate(fraction) if value > 0.5 and row + 1 > height * 0.6]
    return min(hits) if hits else None


def crop_boxes(image: Image.Image, boxes: list[dict], median_w: int, median_h: int) -> list[tuple[str, Image.Image]]:
    width, height = image.size
    side = int(min(median_w, median_h) * 0.97)

    # Align a whole column to one centre and a whole row to one top edge. This
    # keeps the framing identical across moods and drops stray label pixels.
    col_centres: dict[int, int] = {}
    row_tops: dict[int, int] = {}
    for index in range(4):
        column = [box for i, box in enumerate(boxes) if i % 4 == index]
        col_centres[index] = int(statistics.median((box["x0"] + box["x1"]) // 2 for box in column))
    for index in range(3):
        row = [box for i, box in enumerate(boxes) if i // 4 == index]
        row_tops[index] = int(statistics.median(box["y0"] for box in row))

    def placements(current_side: int) -> list[tuple[str, int, int]]:
        out = []
        for index, box in enumerate(boxes):
            centre_x = col_centres[index % 4]
            top = row_tops[index // 4]
            left = max(0, min(centre_x - current_side // 2, width - current_side))
            upper = max(0, min(top, height - current_side))
            out.append((box["mood"], left, upper))
        return out

    laid_out = placements(side)

    # If the sheet draws its labels inside the panels, shrink every crop above
    # the label bar so the strip is not baked into the portraits.
    label_tops = []
    for _, left, upper in laid_out:
        top = label_edge_top(image.crop((left, upper, left + side, upper + side)))
        if top:
            label_tops.append(top)
    if len(label_tops) >= max(3, len(boxes) // 2):
        trimmed = int(statistics.median(label_tops)) - 4
        if 64 < trimmed < side:
            side = trimmed
            laid_out = placements(side)

    return [
        (mood, image.crop((left, upper, left + side, upper + side)))
        for mood, left, upper in laid_out
    ]


def save_portraits(crops: list[tuple[str, Image.Image]], output_dir: Path, size: int, keep_neutral: bool) -> list[str]:
    output_dir.mkdir(parents=True, exist_ok=True)
    written: list[str] = []
    for mood, portrait in crops:
        if keep_neutral and mood == "neutral":
            continue
        path = output_dir / f"{mood}.png"
        portrait.resize((size, size), Image.LANCZOS).save(path)
        written.append(mood)
        print(f"  {mood:<10} -> {path}")
    return written


def update_character_json(folder: Path, written: list[str]) -> None:
    json_path = folder / "character.json"
    data = json.loads(json_path.read_text(encoding="utf-8"))
    portraits = data.setdefault("portraits", {})
    for mood in written:
        portraits[mood] = f"portraits/{mood}.png"
    json_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"updated {json_path}")


def write_preview(crops: list[tuple[str, Image.Image]], path: Path) -> None:
    size = 256
    pad = 6
    cols, rows = 4, 3
    sheet = Image.new("RGB", (cols * size + pad * (cols + 1), rows * size + pad * (rows + 1)), "#101820")
    draw = ImageDraw.Draw(sheet)
    for index, (mood, portrait) in enumerate(crops):
        x = pad + (index % cols) * (size + pad)
        y = pad + (index // cols) * (size + pad)
        sheet.paste(portrait.resize((size, size), Image.LANCZOS), (x, y))
        draw.text((x + 4, y + 4), mood, fill="#ffb000")
    path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(path)
    print(f"preview -> {path}")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path, help="character folder, e.g. characters/evelyn_voss")
    parser.add_argument("--sheet", help="explicit expression sheet path (default: auto-detect in the folder)")
    parser.add_argument("--output", type=Path, help="portrait output directory (default: <folder>/portraits)")
    parser.add_argument("--size", type=int, default=256, help="square output size in px (default: 256)")
    parser.add_argument("--keep-neutral", action="store_true", help="keep the existing neutral.png and portrait path")
    parser.add_argument("--no-update-json", action="store_true", help="do not rewrite character.json")
    parser.add_argument("--dry-run", action="store_true", help="report detected panels without writing")
    parser.add_argument("--preview", type=Path, help="write a contact sheet of the crops here")
    args = parser.parse_args(argv)

    folder = args.folder
    if not folder.is_absolute():
        folder = (Path.cwd() / folder).resolve()
    if not (folder / "character.json").exists():
        raise SystemExit(f"{folder} is not a character folder (missing character.json)")

    sheet_path = find_sheet(folder, args.sheet)
    image = load_image(sheet_path)
    boxes, median_w, median_h = detect_panels(image)
    print(f"sheet: {sheet_path} ({image.width}x{image.height})")
    print(f"median panel: {median_w}x{median_h}")
    for box in boxes:
        print(f"  {box['mood']:<10} ({box['x0']},{box['y0']})-({box['x1']},{box['y1']})")

    crops = crop_boxes(image, boxes, median_w, median_h)
    if args.preview:
        write_preview(crops, args.preview)

    if args.dry_run:
        print("dry run: nothing written")
        return 0

    output_dir = args.output or folder / "portraits"
    if not output_dir.is_absolute():
        output_dir = (Path.cwd() / output_dir).resolve()
    written = save_portraits(crops, output_dir, args.size, args.keep_neutral)

    if not args.no_update_json:
        if output_dir.resolve() == (folder / "portraits").resolve():
            update_character_json(folder, written)
        else:
            print("output is outside the character folder; character.json left unchanged")

    print(f"\nWrote {len(written)} portraits from {sheet_path.name}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
