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
│   ├── characters.js               # generated folder roster (static hosts)
│   ├── activities.json             # activity/date id catalog
│   └── <slug>/
│       ├── character.json          # DatingTarget record
│       └── portraits/
│           └── neutral.png         # 256x256 cell split from date-commander.jpeg
├── tools/
│   ├── build_roster.py             # scans characters/*/ -> characters.js
│   └── split_portraits.py          # re-crops the 4x4 sheet into portraits/
└── date-commander.jpeg             # unsplit 4x4 contact sheet (working source, untracked)
```

Every file is valid against the schema, and every `id` matches its folder name.
There is no hand-maintained index: the folders are the only roster source.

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

- `grid.row` = 0-3 top to bottom, `grid.col` = 0-3 left to right, recorded in
  each `character.json`.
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

## Auto-discovered roster

Character folders are discovered automatically — there is no manifest to edit.

- On a dev server with directory indexes (for example `python3 -m http.server`)
  the page lists `characters/` live, so a new folder appears on reload.
- GitHub Pages and other static hosts cannot list directories. The page then
  loads [`characters/characters.js`](characters.js), a generated list, and
  fetches `characters/<slug>/character.json` itself. Regenerate it after adding,
  removing or renaming a folder:

```bash
python3 tools/build_roster.py           # rewrite characters/characters.js
python3 tools/build_roster.py --check   # fail if it is stale
```

To add a character: create `characters/<slug>/character.json` (schema-valid,
with `id` equal to the folder name), add `portraits/neutral.png`, then run
`tools/build_roster.py`. Its `legacy_id` controls roster order.

## Running the page

`index.html` discovers `characters/<slug>/character.json` at boot, so serve the
folder over HTTP rather than opening it as `file://`:

```bash
cd date-commander
python3 -m http.server 8000
# then open http://127.0.0.1:8000/index.html
```

If no character folders can be found the roster shows a "CHARACTER DATABASE
OFFLINE" notice instead of failing silently. Folders whose `character.json`
is missing or whose `id` does not match the folder are skipped with a console
warning.

## Gameplay save state

Character files are static templates. The live relationship state for the
browser game is kept in `localStorage` under `gemini_sector_privateer_save_v1`:

| field | meaning |
| --- | --- |
| `rapport` | per-slug relationship score, 0–100; never silently floored |
| `bonded` | per-slug wingmate bond flag (revoked below 50% on debrief) |
| `energy` | the MC's remaining energy for the current rendezvous (0–100) |
| `turn` | actions taken in the current rendezvous |
| `discovery` | `{ "<slug>": { "<fact>": true } }` — facts learned so far |

Characters start classified: the roster, dossier, nav-map and date header show
only the portrait and slot until a fact is discovered. `CHAT` reveals personal
facts in this order — `name`, `callsign`, `role`, `faction`, `ship`,
`appearance`, `bio`. `OBSERVE` reveals preferences — `fav_base`, `loved`,
`liked`, `disliked`. Gifting the right or wrong cargo confirms `loved`,
`liked` or `disliked`. Discovery is permanent per save.

Energy is 100 at the start of each rendezvous and is spent per action:
`CHAT` 10, `SHOW AFFECTION` 20, `OBSERVE` 10, gift 10 (+ cargo cost). The
rendezvous ends when energy drops below 10 or the player ends it early. A
known favoured port still grants +12 rapport on arrival; an undiscovered one
grants nothing and is not highlighted.

Rapport tiers: 75+ `WINGMATE`, 50–74 `ALLY`, 25–49 `COLD`, under 25
`HOSTILE`. Reaching 75+ confirms the pilot's identity and unlocks their
written ending; dropping below 50 revokes an existing bond.
