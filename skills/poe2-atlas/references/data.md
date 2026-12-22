# Data and commands

`scripts/atlas.py` runs with `uv run`; uv installs Python and Pillow if needed. Every command exits with 1 on an error and prints it as `ERROR …`.

| Command | Does |
|---|---|
| `fetch [--lang ru]` | Downloads tree data, texts and art into the cache. English always; `--lang` adds a language (`ru de fr es pt ja ko th zh`), repeatable, and keeps those already in the cache. Art that is in the cache is not loaded again |
| `list` | The trees with their points |
| `list <tree>` | The nodes of a tree by distance from its start: id, name, type, requirement, text, options. `--type notable,choice`, `--search <text>`, `--lang`, `--json` |
| `route <plan.json>` | Writes the full `order` of each tree with `targets` into the plan, then validates |
| `validate <plan.json>` | Checks the plan |
| `render <plan.json> -o <index.html>` | Validates and writes the page: one file, no external requests, about 2.5 MB |

Trees: `Core`, `Ritual`, `Breach`, `Delirium`, `Abyss`, `Incursion` (Atziri's Temple), `Expedition`.

The cache is `atlas/<game version>/` in `~/.cache/pobpoe2mcp` (`POB_MCP_HOME` changes it). Commands use the version fetched last; `--game` selects another.

## Sources

| Source | Gives | Freshness |
|---|---|---|
| [RePoE](https://repoe-fork.github.io/poe2/) | Nodes, texts, layout, connections, wording of stats | Current client build; its version is the game version that `fetch` prints |
| [poe2db](https://poe2db.tw/us/Atlas_passive_skill) | Options of the choice nodes, requirements, art | The option file has its own date, which `fetch` prints; it can be older than the patch |

An option is **confirmed** if the node's own text is the same in both sources and the option's wording exists in the current build. This does not prove its numbers. Everything else is marked "possibly out of date" in `list`, as a warning in `validate` and on the page. If such an option matters, look it up in the game or on poe2db.

`hidden:` lines in `list` are effects the game does not show. They come from the raw data and never appear on the page.

If poe2db moves its files to a new version folder, `fetch` fails with HTTP 404: pass `--poe2db-version`, for example `1.1`.

## Plan

```json
{
  "title": "Atlas: Ritual first",
  "lang": "en",
  "search": "Optional: what the page is about, for the search of the host.",
  "league": "League name",
  "summary": "One short paragraph for the top of the page.",
  "trees": {
    "Ritual": {
      "points": 20,
      "allocated": ["111"],
      "targets": ["222", "333"],
      "fill": true,
      "choices": {"333": 4444},
      "notes": {"222": "Why this node, in one sentence."},
      "stages": [{"title": "Until the first boss", "until": "333"}],
      "note": "One or two sentences on the tree."
    }
  },
  "sections": [
    {"title": "Tablets", "text": "…", "items": ["…"], "table": {"head": ["When", "What"], "rows": [["…", "…"]]}}
  ],
  "sources": [{"title": "Guide", "url": "https://…", "date": "2026-12-22"}]
}
```

| Field of a tree | Meaning |
|---|---|
| `points` | Points to plan for, already spent ones included. Leave it out for the whole tree |
| `allocated` | Nodes the player already has |
| `targets` | Nodes in the order of their value |
| `fill` | `false` stops after the targets; the default goes on until the points are spent |
| `order` | Every node in the order of allocation. `route` writes it from `targets`; without `targets` it is yours |
| `choices` | Option id for each choice node |
| `stages` | Steps offered on the page; `until` is the last node of the stage |

- The order of `trees` is the order of the tabs. Trees that are not in the plan are drawn as not planned.
- `route` takes the shortest way to each target and avoids passing through a node with a requirement. Then it takes the remaining notables and choice nodes, those without a requirement first, and small nodes last. It sets `game` to the version of the data.
- Free core nodes cost no point and unlock by entering a unique map. Leave them out.
- All texts of the plan are shown as plain text.
- `lang` is the language of the player: page labels and your own texts. Names, effects, requirements and options of the nodes are English; if `lang` is in the cache, the node name in that language is the second line and the search finds it too. For a player whose game client is not English, set `"game_lang"` to its language code.
- The labels of the page exist in English and Russian. For another language add a top-level object `ui` to the plan; its keys are those of `UI.en` in `assets/page.html`.

## Layout

Position of a node: `angle = 2π · position / skills_per_orbit[radius]`, `x = group.x + R · sin(angle)`, `y = group.y − R · cos(angle)` with `R = orbit_radii[radius]`. A connection with spline `±n` is an arc of orbit radius `n`; the sign gives the side. 11 Abyss connections have the value `2147483647`; its meaning is unknown, and they are drawn straight. The place of the main background is not in the data; it is a constant in `atlas.py`, checked by eye for 1.0.0.
