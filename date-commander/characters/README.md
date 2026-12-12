# Date Commander — Character Roster

Sixteen dating targets for the Gemini Sector romance sim, one folder each.
Data follows the **DatingTarget** JSON Schema at
[`../schemas/dating-target.schema.json`](../schemas/dating-target.schema.json).

## Layout

```
date-commander/
├── schemas/
│   └── dating-target.schema.json   # DatingTarget schema (draft 2020-12)
├── characters/
│   ├── index.json                  # roster manifest (order, legacy id, grid cell)
│   ├── activities.json             # activity/date id catalog
│   └── <slug>/
│       ├── character.json          # DatingTarget record
│       └── portraits/
│           └── neutral.png         # 256x256 cell split from date-commander.jpeg
├── tools/
│   └── split_portraits.py          # re-crops the 4x4 sheet into portraits/
└── date-commander.jpeg             # unsplit 4x4 contact sheet (working source, untracked)
```

Every file is valid against the schema, and every `id` matches its folder name.

## Roster

| slot | id | name | grid |
| --- | --- | --- | --- |
| 01 | `gavin_drake` | Gavin Drake | [0,0] |
| 02 | `talia_vance` | Talia Vance | [0,1] |
| 03 | `vance_sterling` | Cmdr. Vance Sterling | [0,2] |
| 04 | `mei_ling_zhou` | Mei-Ling Zhou | [0,3] |
| 05 | `marcus_cole` | Marcus Cole | [1,0] |
| 06 | `cassian_holt` | Cassian Holt | [1,1] |
| 07 | `astrid_lindholm` | Astrid Lindholm | [1,2] |
| 08 | `victor_kael` | Victor Kael | [1,3] |
| 09 | `kenji_takahashi` | Kenji Takahashi | [2,0] |
| 10 | `sofia_reyes` | Sofia Reyes | [2,1] |
| 11 | `magnus_krall` | Magnus Krall | [2,2] |
| 12 | `liam_oconnor` | Liam O’Connor | [2,3] |
| 13 | `maya_navarro` | Maya Navarro | [3,0] |
| 14 | `brock_callahan` | Brock Callahan | [3,1] |
| 15 | `evelyn_voss` | Evelyn Voss | [3,2] |
| 16 | `dante_thorne` | Dante Thorne | [3,3] |

## Portrait art

The source sheet is a single 1024x1024 image holding a 4x4 grid of 256x256
faces. Each face was split into its own character folder:

- `grid.row` = 0-3 top to bottom, `grid.col` = 0-3 left to right.
- Only `neutral` art exists, so `portraits` maps just `"neutral"`; the game
  falls back to it for every mood.
- To add a mood, drop `portraits/<mood>.png` in the character folder and add
  `"<mood>": "portraits/<mood>.png"` to `portraits`. Keys used by the page:
  `steady`, `intrigued`, `pulse`, `hostile`.

Regenerate the split files from the sheet with:

```bash
python3 tools/split_portraits.py
```

## Extension fields

The schema leaves the root object open (`additionalProperties` is not
`false`), so each record also carries the fields the page already needed:

| field | meaning |
| --- | --- |
| `legacy_id` | original numeric id, used to migrate older save games |
| `callsign`, `faction`, `ship`, `role`, `gender`, `appearance` | dossier text |
| `fav_base` | favoured port archetype (`refinery`, `mining`, `pleasure`, `agricultural`, `pirate`, `naval`) |
| `base_affection` | starting rapport |
| `grid` | source cell in the 4x4 sheet |
| `dialogue.stages` | the three written date stages (prompt + choices) |
| `dialogue.ending_summary` | ending text |

`preferences.gifts` uses the game's commodity ids (`grain`, `tobacco`,
`liquor`, `holographics`, `furs`, `luxury_food`, `brilliance`,
`generic_food`). `preferences.activities` uses ids from
[`characters/activities.json`](activities.json), the shared date-activity
catalog.

Known data quirk carried over from the original roster: Kenji Takahashi's
`preferences.gifts.disliked` contains `"pirate"`, which is a faction, not a
commodity id.

## Running the page

`index.html` fetches `characters/index.json` and each `character.json` at boot,
so serve the folder over HTTP rather than opening it as `file://`:

```bash
cd date-commander
python3 -m http.server 8000
# then open http://127.0.0.1:8000/index.html
```

If character data cannot be fetched the roster shows a "CHARACTER DATABASE
OFFLINE" notice instead of failing silently.
