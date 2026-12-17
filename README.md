# Gemini Sector Hub

Fan site and companion tools for the Gemini Sector (Wing Commander: Privateer).
Static HTML/CSS/JavaScript served by GitHub Pages; no build step.

## Site map

| Page | What it is | Main content lives in |
| --- | --- | --- |
| [`index.html`](index.html) | Home page: links, calendar, Seelig's Scrap Run | the card links in the page; game in `game.js` |
| [`character/`](character/index.html) | Character generator that outputs JSON | `character/script.js` |
| [`mission/`](mission/index.html) | Mission JSON generator and AI helpers | `mission/generator.js`, `mission/factions.json`, `mission/environments.json` |
| [`man/`](man/commands.html) | Searchable player/GM command manuals | `man/commands.json` (update scripts in `man/`) |
| [`ships/`](ships/index.html) | Ship and weapon viewer | `ships/ships_and_weapons.db`, images in `ships/img/vdu/` |
| [`universe/`](universe/index.html) | 3D jump map and trip planner | `universe/wcuniverse.json` |
| [`minerals/`](minerals/index.html) | Asteroid cargo and mineral prices | the `MINERALS` array in the page |
| [`nomad_virtues/`](nomad_virtues/index.html) | "Seryne's Trial" personality test | `nomad_virtues/virtues.json` |
| [`comic/`](comic/index.html) | Thrak & Timmy Sunday comics archive | the `EPISODES` array in the page; art in `images/comic/` |
| [`date-commander/`](date-commander/index.html) | Gemini Sector Rendezvous romance sim | `date-commander/characters/<slug>/character.json` |
| [`marine-commander/`](marine-commander/index.html) | Live tactical battlemap | see `marine-commander/README.md` |
| [`bridge/`](bridge/index.html) | Operations Commander manual | pandoc-rendered HTML |
| [`starfield.html`](starfield.html) | Standalone SVG starfield generator | inline script |

## Shared pieces

- `header.js` injects the page header, breadcrumb and per-page tagline. Add a
  folder to its `pageMapping` when adding a new section.
- `footer.js` injects the legal disclaimer.
- `styles.css` holds the shared dark-space theme. Pages may add page-local
  styles in a `<style>` block.
- `image-hover.js` provides the card hover swap used on the home page.

## Local preview

```bash
python3 -m http.server 8000
# open http://127.0.0.1:8000/
```

Some pages fetch JSON or browser databases, so use a server rather than
opening the files directly.

## More documentation

- [`GEMINI.md`](GEMINI.md) — project conventions and maintenance workflows.
- [`date-commander/characters/README.md`](date-commander/characters/README.md) —
  character schema, art pipeline and save state.
- [`mission/readme.md`](mission/readme.md) — mission format and MCP server.
- [`marine-commander/README.md`](marine-commander/README.md) — battlemap and
  first-person deck-walk app.

## Unlinked / legacy files

`index_new.html`, `universe/index.old.html`,
`marine-commander/marine_commander.html`, and the `test_*.js` scripts are kept
for reference and are not part of the current navigation.
