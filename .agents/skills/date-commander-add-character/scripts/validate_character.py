#!/usr/bin/env python3
"""Validate one Date Commander character folder.

Usage:
    python3 .agents/skills/date-commander-add-character/scripts/validate_character.py \
        date-commander/characters/<slug>

Checks the DatingTarget JSON schema (when jsonschema is installed), the
folder/id match, the eleven mood portraits, activity catalog ids, and the
extension fields the page reads. Exits non-zero if any error is found.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

MOODS: list[str] = [
    "neutral", "happy", "blushing", "sad", "annoyed", "surprised",
    "steady", "intrigued", "pulse", "hostile", "win",
]
GENDERS: list[str] = ["MAN", "WOMAN", "TRANS", "MtF", "FtM", "NON_BINARY", "NOT_APPLICABLE"]
SLUG_RE = re.compile(r"^[a-z0-9_]+$")
SCRIPT = Path(__file__).resolve()
REPO_ROOT = SCRIPT.parents[4]
SCHEMA_PATH = REPO_ROOT / "date-commander" / "schemas" / "dating-target.schema.json"
ACTIVITIES_PATH = REPO_ROOT / "date-commander" / "characters" / "activities.json"


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__.strip(), file=sys.stderr)
        return 2

    folder = Path(argv[0])
    if not folder.is_absolute():
        folder = (Path.cwd() / folder).resolve()
    errors: list[str] = []
    warnings: list[str] = []

    if not folder.is_dir():
        print(f"ERROR: not a directory: {folder}")
        return 1

    json_path = folder / "character.json"
    if not json_path.is_file():
        print(f"ERROR: missing {json_path}")
        return 1

    try:
        data = load_json(json_path)
    except json.JSONDecodeError as exc:
        print(f"ERROR: invalid JSON in {json_path}: {exc}")
        return 1

    if not isinstance(data, dict):
        print(f"ERROR: {json_path} must contain a JSON object")
        return 1

    # Schema validation, when the optional dependency is available.
    try:
        import jsonschema
    except ImportError:
        warnings.append("jsonschema is not installed; skipped JSON Schema validation")
    else:
        schema = load_json(SCHEMA_PATH)
        validator = jsonschema.Draft202012Validator(schema)
        for error in sorted(validator.iter_errors(data), key=lambda e: list(e.path)):
            where = "/".join(str(part) for part in error.path) or "(root)"
            errors.append(f"schema {where}: {error.message}")

    # Identity and basic fields.
    slug = folder.name
    if data.get("id") != slug:
        errors.append(
            f"id {data.get('id')!r} does not match folder name {slug!r}; "
            "build_roster.py and the page both require equality"
        )
    if not SLUG_RE.match(slug):
        warnings.append(f"folder slug {slug!r} is not lowercase letters/digits/underscore")
    if not isinstance(data.get("name"), str) or not data["name"].strip():
        errors.append("name must be a non-empty string")
    if data.get("gender") not in GENDERS:
        warnings.append(f"gender {data.get('gender')!r} is not one of {GENDERS}")
    if data.get("default_mood") not in MOODS:
        errors.append(f"default_mood {data.get('default_mood')!r} is not one of {MOODS}")

    # Portraits: all eleven moods, and local files must exist.
    portraits = data.get("portraits") if isinstance(data.get("portraits"), dict) else {}
    for mood in MOODS:
        path = portraits.get(mood)
        if not isinstance(path, str) or not path:
            errors.append(f"portraits is missing mood {mood!r}")
            continue
        if re.match(r"^(https?:|/|data:)", path):
            warnings.append(f"portraits.{mood} points outside the character folder: {path}")
        elif not (folder / path).is_file():
            errors.append(f"portraits.{mood} file not found: {folder / path}")

    # Preferences.
    prefs = data.get("preferences") if isinstance(data.get("preferences"), dict) else {}
    activities = prefs.get("activities") if isinstance(prefs.get("activities"), dict) else {}
    catalog_path = ACTIVITIES_PATH
    catalog: set[str] = set()
    if catalog_path.is_file():
        raw = load_json(catalog_path)
        catalog = {entry["id"] for entry in raw.get("activities", []) if "id" in entry}
    else:
        warnings.append(f"activity catalog not found: {catalog_path}")
    for bucket in ("loved", "liked", "disliked"):
        for activity in activities.get(bucket, []) or []:
            if catalog and activity not in catalog:
                errors.append(f"preferences.activities.{bucket} has unknown id {activity!r}")

    gifts = prefs.get("gifts") if isinstance(prefs.get("gifts"), dict) else {}
    for bucket in ("loved", "liked", "disliked"):
        if bucket not in gifts:
            warnings.append(f"preferences.gifts.{bucket} is missing")

    # Fields the page reads beyond the base schema.
    for field in (
        "legacy_id", "gender", "callsign", "faction", "ship", "role",
        "appearance", "fav_base", "base_affection", "grid", "dialogue",
    ):
        if field not in data:
            warnings.append(f"extension field {field!r} is missing")
    grid = data.get("grid")
    if isinstance(grid, dict):
        for key in ("row", "col"):
            if grid.get(key) not in (0, 1, 2, 3):
                warnings.append(f"grid.{key} should be 0-3")
    dialogue = data.get("dialogue")
    if isinstance(dialogue, dict):
        stages = dialogue.get("stages")
        if not isinstance(stages, list) or len(stages) != 3:
            warnings.append("dialogue.stages should contain exactly three stages")
        else:
            for index, stage in enumerate(stages, start=1):
                choices = stage.get("choices") if isinstance(stage, dict) else None
                if not isinstance(choices, list) or len(choices) != 3:
                    warnings.append(f"dialogue.stages[{index}] should have three choices")
                elif any(choice.get("mood") not in MOODS for choice in choices):
                    warnings.append(f"dialogue.stages[{index}] has a choice with an unknown mood")
        if not dialogue.get("ending_summary"):
            warnings.append("dialogue.ending_summary is missing")

    for message in warnings:
        print(f"WARN: {message}")
    for message in errors:
        print(f"ERROR: {message}")

    if errors:
        print(f"FAILED: {folder} has {len(errors)} error(s)")
        return 1

    print(f"OK: {folder} ({data.get('name', slug)}), {len(MOODS)} mood portraits present")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
