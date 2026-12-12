#!/usr/bin/env python3
"""Re-split the 4x4 portrait contact sheet into per-character portrait files.

The sheet (date-commander.jpeg) is a working source file and is intentionally
untracked; the split art under characters/<slug>/portraits/ is what ships.

Character folders are auto-discovered: every characters/<slug>/character.json
provides its 4x4 `grid` cell and its `portraits.neutral` output path.

Usage:
    python3 tools/split_portraits.py [--sheet path/to/sheet.png] [--size 256]

Requires Pillow (pip install Pillow).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SHEET = ROOT / "date-commander.jpeg"
CHARACTERS_DIR = ROOT / "characters"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sheet", type=Path, default=DEFAULT_SHEET)
    parser.add_argument(
        "--size",
        type=int,
        default=0,
        help="Optional square output size in px (default: natural cell size).",
    )
    args = parser.parse_args()

    if not args.sheet.exists():
        parser.error(f"sheet not found: {args.sheet}")

    records = []
    for path in sorted(CHARACTERS_DIR.glob("*/character.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        grid = data.get("grid") or {}
        neutral = (data.get("portraits") or {}).get("neutral")
        if grid.get("row") is None or grid.get("col") is None:
            print(f"skip {path.parent.name}: no grid cell recorded")
            continue
        if not neutral or neutral.startswith(("http:", "https:", "/", "data:")):
            print(f"skip {path.parent.name}: no relative portraits.neutral path")
            continue
        records.append((path.parent, data["id"], grid["row"], grid["col"], neutral))

    if not records:
        parser.error(f"no character folders found under {CHARACTERS_DIR}")

    sheet = Image.open(args.sheet).convert("RGB")
    cell_w, cell_h = sheet.width // 4, sheet.height // 4

    for folder, slug, row, col, neutral in records:
        cell = sheet.crop((col * cell_w, row * cell_h, (col + 1) * cell_w, (row + 1) * cell_h))
        if args.size:
            cell = cell.resize((args.size, args.size), Image.LANCZOS)
        out = folder / neutral
        out.parent.mkdir(parents=True, exist_ok=True)
        cell.save(out)
        print(f"{slug:<18} grid[{row},{col}] -> {out.relative_to(ROOT)}")

    print(f"\nWrote {len(records)} portraits from {args.sheet.name} "
          f"({sheet.width}x{sheet.height}, {cell_w}x{cell_h} cells).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
