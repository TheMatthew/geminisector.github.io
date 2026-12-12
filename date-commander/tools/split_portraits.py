#!/usr/bin/env python3
"""Re-split the 4x4 portrait contact sheet into per-character portrait files.

The sheet (date-commander.jpeg) is a working source file and is intentionally
untracked; the split art under characters/<slug>/portraits/ is what ships.

Grid convention: 4 columns x 4 rows, read left-to-right, top-to-bottom. Each
character's cell is recorded in characters/index.json as {"row": R, "col": C}.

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
MANIFEST = ROOT / "characters" / "index.json"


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

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    sheet = Image.open(args.sheet).convert("RGB")
    cell_w, cell_h = sheet.width // 4, sheet.height // 4

    for entry in manifest["characters"]:
        row, col = entry["grid"]["row"], entry["grid"]["col"]
        cell = sheet.crop((col * cell_w, row * cell_h, (col + 1) * cell_w, (row + 1) * cell_h))
        if args.size:
            cell = cell.resize((args.size, args.size), Image.LANCZOS)
        out = ROOT / entry["portrait"]
        out.parent.mkdir(parents=True, exist_ok=True)
        cell.save(out)
        print(f"{entry['id']:<18} grid[{row},{col}] -> {out.relative_to(ROOT)}")

    print(f"\nWrote {len(manifest['characters'])} portraits from {args.sheet.name} "
          f"({sheet.width}x{sheet.height}, {cell_w}x{cell_h} cells).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
