---
name: date-commander-add-character
description: Add a dating target to Date Commander from a character JSON record and a 4x3 expression sheet. Use when asked to add or import a Date Commander character, turn a character JSON plus expression sheet into mood portraits, or fix a new character folder that fails to load in the game.
---

# Add a Date Commander Character

Turns a DatingTarget JSON record and one expression sheet image into a complete
`date-commander/characters/<slug>/` folder with all eleven mood portraits and an
updated static roster.

## Inputs

- A character JSON record that follows
  `date-commander/schemas/dating-target.schema.json`.
- An expression sheet image laid out as **4 columns x 3 rows**: eleven mood
  panels in the order below, plus a data card in the bottom-right slot.
- A slug (lowercase folder name). Ask for any missing input; do not invent
  dialogue, preferences, biography text, or credits.

Mood panel order, left to right and top to bottom:
`neutral`, `happy`, `blushing`, `sad`, `annoyed`, `surprised`, `steady`,
`intrigued`, `pulse`, `hostile`, `win`.

## Hard rules

- The folder name, `character.json`'s `id`, and the slug are the same string
  (for example `vera_vega`, not `vera`). `build_roster.py` fails and the page
  skips the folder on a mismatch.
- Use a 4x3 expression sheet. The older 4x4 contact sheet path uses
  `date-commander/tools/split_portraits.py`, not this workflow.
- Let `extract_expressions.py` write `portraits/<mood>.png` and update the
  `portraits` map. Do not hand-crop or hand-edit the mood paths.
- Keep the source sheet in the character folder; existing sheets are tracked.
  Keep only one sheet there unless you pass `--sheet`.
- Never hand-edit `characters/characters.js`; regenerate it.
- Do not change an already-shipped character's `id`: save data is keyed by it.
  `legacy_id` only migrates old numeric save keys.

## Workflow

Run commands from the repository root unless noted.

### 1. Pick the slug and inspect the JSON

Read the supplied JSON first. If its `id` does not match the intended folder
name, fix the `id` (or the slug decision) before creating anything. Check that
the record has the schema's required fields and the game-facing extension
fields listed under "Record checklist" below.

### 2. Create the folder and drop in both sources

```bash
mkdir -p date-commander/characters/<slug>
cp /path/to/character.json date-commander/characters/<slug>/character.json
cp /path/to/expression-sheet.webp date-commander/characters/<slug>/<slug>.webp
```

Naming the sheet `<slug>.webp` (or a name containing `expression`, `sheet`, or
`stance`) keeps auto-detection deterministic.

### 3. Validate the JSON before touching art

```bash
python3 .agents/skills/date-commander-add-character/scripts/validate_character.py \
  date-commander/characters/<slug>
```

The script checks the schema, the id/folder match, portrait files, activity
catalog ids, and the fields the page needs. Fix errors now; missing portrait
files are expected until step 4.

### 4. Extract the expression portraits

Dry-run first to confirm all eleven panels are found:

```bash
python3 date-commander/tools/extract_expressions.py \
  date-commander/characters/<slug> --dry-run

python3 date-commander/tools/extract_expressions.py \
  date-commander/characters/<slug> \
  --preview /tmp/<slug>_sheet_preview.png
```

Inspect the preview image. Every crop should be one clean face with no label bar
or neighbour panel showing. The command writes eleven PNGs and rewrites the
`portraits` map in `character.json`.

- Pass `--keep-neutral` only when an existing, approved neutral portrait must
  be preserved.
- Pass `--sheet PATH` when auto-detection could pick the wrong image.
- If detection reports "is this a 4x3 expression sheet?", stop and obtain a
  correct 4x3 sheet (or use the 4x4 `split_portraits.py` path). Do not ship
  guessed crops.

### 5. Re-run validation and regenerate the roster

```bash
python3 .agents/skills/date-commander-add-character/scripts/validate_character.py \
  date-commander/characters/<slug>

python3 date-commander/tools/build_roster.py
python3 date-commander/tools/build_roster.py --check
```

The check must pass, and `date-commander/characters/characters.js` must contain
the new slug. Roster order comes from `legacy_id`, not from alphabetical or
README order.

### 6. Update docs and verify in the page

- Add the character to the roster table and target count in
  `date-commander/characters/README.md` when the user wants the docs kept in
  sync.
- Serve the folder over HTTP and confirm the character appears with all moods:

  ```bash
  cd date-commander && python3 -m http.server 8000
  # open http://127.0.0.1:8000/index.html
  ```

- Check `git status` / `git diff` for exactly the new folder, regenerated
  `characters.js`, and any README update. Do not commit unless asked.

## Record checklist

Required by the schema: `id`, `name`, `default_mood`, `portraits` (must include
`neutral`), `preferences` (`gifts` and `activities`), and `state`.

The game also relies on these extension fields:

| field | notes |
| --- | --- |
| `legacy_id` | numeric roster sort key and old-save migration key |
| `callsign`, `faction`, `ship`, `role`, `appearance` | dossier text |
| `gender` | `MAN`, `WOMAN`, `MtF`, `FtM`, `NON_BINARY`, or `NOT_APPLICABLE` (for species such as certain aliens) |
| `fav_base` | `refinery`, `mining`, `pleasure`, `agricultural`, `pirate`, or `naval` |
| `base_affection` | starting rapport |
| `grid` | source cell, `{ "row": 0-3, "col": 0-3 }` |
| `dialogue.stages` | three stages, each with `prompt` and three `choices` (`text`, `delta`, `mood`, `reply`) |
| `dialogue.ending_summary` | ending text |

`preferences.gifts` uses commodity ids (`grain`, `tobacco`, `liquor`,
`holographics`, `furs`, `luxury_food`, `brilliance`, `generic_food`).
`preferences.activities` must use ids from
`date-commander/characters/activities.json`. Keep `credits.portraits` attributed
per mood when the art is supplied.

## Common failures

| symptom | cause and fix |
| --- | --- |
| `build_roster.py` reports the id does not match the folder | Make `id` equal the folder name (or rename the folder to match). |
| `no expression sheet found` | Put the sheet in the character folder or pass `--sheet`. |
| `could not read the <mood> panel` | Wrong grid layout, wrong sheet, or badly cropped source; get a 4x3 sheet. |
| Character missing on the page | Regenerate the roster, confirm the id match, then hard-refresh. |
| Portrait 404 | Use paths relative to the character folder, `portraits/<mood>.png`. |
| Unknown activity in validation | Replace it with an id from `activities.json`. |
