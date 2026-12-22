# pobpoe2mcp

MCP server and CLI for **Path of Building (PoE2)**. It runs the real PoB engine headless, so an AI agent can create, edit and measure builds with PoB's own numbers.

## Install

Requirements:

- Windows x64, [uv](https://docs.astral.sh/uv/) and [Git](https://git-scm.com/). uv installs Python if needed.
- 1.1 GB of free disk space for Path of Building (PoB): a 495 MB download, 550 MB once installed.

### Claude Code

- Install the plugin; it contains the server and the [skills](#skills). Run these commands one at a time:

  ```
  /plugin marketplace add svitkovsergey/pobpoe2mcp
  /plugin install pobpoe2mcp@pobpoe2mcp
  ```

- Restart Claude Code and call a skill: `/pobpoe2mcp:poe2-build 'Duelist' 'Cyclone'` or `/pobpoe2mcp:poe2-atlas 'Delirium, Abyss, Ritual'`.

### Other agents (example: Codex)

These steps follow the Codex documentation and are not tested yet.

1. Add the MCP server:

   ```powershell
   codex mcp add pob -- uvx --from git+https://github.com/svitkovsergey/pobpoe2mcp pob-mcp
   ```

2. In `~/.codex/config.toml`, add these lines to the existing `[mcp_servers.pob]` section; some calculations take minutes:

   ```toml
   startup_timeout_sec = 120
   tool_timeout_sec = 330
   ```

3. Copy the skills:

   ```powershell
   git clone --depth 1 https://github.com/svitkovsergey/pobpoe2mcp "$env:TEMP\pobpoe2mcp"
   New-Item -ItemType Directory -Force "$HOME\.agents\skills" | Out-Null
   Copy-Item -Recurse -Force "$env:TEMP\pobpoe2mcp\skills\*" "$HOME\.agents\skills"
   Remove-Item -Recurse -Force "$env:TEMP\pobpoe2mcp"
   ```

4. Restart Codex and call a skill: `$poe2-build Duelist Cyclone` or `$poe2-atlas Delirium, Abyss, Ritual`.

Any other MCP client: copy the folders in [skills](skills) from this repository into its skills directory, if it has one, and add this server entry (for Claude Code without the plugin: `.mcp.json` in your project):

```json
{
  "mcpServers": {
    "pob": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/svitkovsergey/pobpoe2mcp", "pob-mcp"]
    }
  }
}
```

The Codex commands and the server entry install the head of `main`. For a fixed [version](#versions), append its tag to the `git+https` address (`…/pobpoe2mcp@vX.Y.Z`) and add `--branch vX.Y.Z` to `git clone`.

### First start

The first start downloads PoB in the background; until it is ready, tools answer with the progress. To download it beforehand:

```
uvx --from git+https://github.com/svitkovsergey/pobpoe2mcp pob-cli setup
```

### Differences by agent

- **Build page and atlas page**: always a local interactive `index.html`. Claude also publishes it as a private artifact if it has an artifact tool.
- **[Environment variables](#path-of-building-version)**:
  - Claude Code plugin: the `env` object of `settings.json`
  - Codex: `[mcp_servers.pob.env]` in `config.toml`
  - Other clients: the `env` object of the server entry, for example `"env": {"POB_DIR": "D:/pob2"}`

### Update

- **Claude Code plugin**: `/plugin marketplace update pobpoe2mcp`, then **Update now** for the plugin in `/plugin`, then restart Claude Code. It updates when the version changes, not on every commit.
- **Codex and others**: change the tag if you set one, copy the skills again and restart the client.

## Features

- 25 tools, plus `eval_lua` for debugging: passive tree, gems, items, config, stats, node power, weapon sets, rotations, comparison of variants, tree search, import and export.
- Includes two agent skills: one plans a complete build, from meta research to import codes; the other plans the endgame atlas trees.
- Downloads and verifies Path of Building on first use.
- Calculates the average DPS of a rotation for skills with several parts; a Cyclone profile is included.
- Fills gaps in PoB's PoE2 1.0 data in memory, without changing PoB's files.

## Path of Building version

The default is release **v0.27.0** (PoE2 1.0.0c), the only one this project is tested with. Its checksums are pinned. `POB_VERSION` selects another final release; its checksum comes from GitHub.

`pob-cli setup` also takes `--version X.Y.Z`, and `--archive FILE.zip` for an archive of that version you already have. This only prepares the release; set `POB_VERSION` to use it.

Environment variables ([where to set them](#differences-by-agent)):

| Variable | Meaning | Default |
|---|---|---|
| `POB_VERSION` | PoB release to use | `0.27.0` |
| `POB_DIR` | Your own PoB directory; nothing is downloaded. Copy `HeadlessWrapper.lua` and `_SimpleGraphic.def.lua` into it from `src` of the same PoB release tag | |
| `POB_MCP_HOME` | Cache for PoB, logs and atlas data | `~/.cache/pobpoe2mcp` |
| `POB_MCP_DATA` | Directory for `engine.log` | `data` in `POB_MCP_HOME` |
| `POB_MCP_TIMEOUT` | Seconds per engine call | `300` |
| `POB_MCP_EVAL` | `1` offers `eval_lua` over MCP | |
| `POB_MCP_NO_PATCH` | `1` turns the [data patch](docs/rotation.md#data-patch) off | |

## Tools

| Tool | Purpose |
|---|---|
| `new_build`, `load_build`, `save_build`, `export_code` | Start, load, save and export a build (XML or PoB code) |
| `set_character` | Class, ascendancy, level |
| `search_nodes`, `alloc_nodes`, `dealloc_nodes`, `get_tree` | Passive tree with automatic pathing |
| `node_power` | Rank unallocated nodes by gain in any stat |
| `search_gems`, `set_skills`, `get_skills` | Gems, supports, socket groups |
| `search_items`, `equip_item`, `list_items` | Uniques, bases, equipment from item text; warnings about mods that cannot exist |
| `weapon_sets` | Weapon sets 1-3 and the skills bound to them |
| `set_config`, `list_config_options` | Configuration tab and custom modifiers |
| `get_stats` | Any PoB output value |
| `rotation_dps` | Peak and rotation average of any skill, by damage part |
| `cyclone_dps` | `rotation_dps` for Cyclone, with a fixed setup time |
| `compare_variants` | Many changes of supports, items, config or passives in one call; the build stays as it is. [Details](docs/search.md) |
| `optimize_tree` | Improves the passive tree of the loaded build by swapping branches. [Limits](docs/search.md#what-to-expect) |
| `engine_info`, `eval_lua` | Versions and applied patch; debugging |

One build is held in memory. Every change recalculates it and reports what PoB did not accept; a change that fails leaves the build as it was, except that `alloc_nodes` and `dealloc_nodes` still apply the nodes their `errors` do not list. If the engine stopped, the next call restarts it and says that the build must be loaded again.

A long `optimize_tree` run (many `evaluations`) can exceed the engine timeout: raise `POB_MCP_TIMEOUT` and the client's tool timeout.

`eval_lua` runs arbitrary Lua with your user's permissions. The MCP server offers it only with `POB_MCP_EVAL=1`; `pob-cli` always has it. Enable it only for clients you trust.

## CLI

Install the command with `uv tool install git+https://github.com/svitkovsergey/pobpoe2mcp`.

```
pob-cli info
pob-cli tools
pob-cli call search_nodes query="max life" type=notable limit=5
pob-cli run examples/cyclone_l90.json --out result.json --quiet
pob-cli run step.json --build my.xml --save my.xml
```

`run` executes a JSON list of `{"tool": ..., "args": {...}}` in one engine process. `--build` loads a build before the calls, `--save` saves it afterwards. Clone the repository to run the [examples](examples).

## Skills

Call them as shown under [Install](#install), or ask for a PoE2 build or an atlas plan in plain words.

**`poe2-build`** researches the current meta and patch, measures every choice in PoB, audits the result and delivers layouts for each level stage, three gear sets, import codes and a build page. [A Cyclone Duelist](skills/poe2-build/references/example-cyclone-duelist.md) is a complete example.

**`poe2-atlas`** takes the content you want to farm and plans the atlas passive trees: the order of allocation in each tree, the option in every choice node, tablets and waystones. It delivers one HTML page with all seven trees in the in-game art, tooltips and a searchable list. It does not use the `pob` server or Path of Building, only uv. Tree data and art are downloaded on first use from [RePoE](https://github.com/repoe-fork/poe2) and [poe2db](https://poe2db.tw) and take about 2 MB in the cache; they belong to Grinding Gear Games and are for personal, non-commercial use, so keep the pages private.

## Rotations

PoB computes each stat set of a skill separately. `rotation_dps` combines them: PoB supplies the hits with all modifiers, a skill profile supplies rates and timing. The skill must be in the main socket group.

```
pob-cli call rotation_dps profile=cyclone scenario=boss_opening --build my.xml
```

`cyclone` is bundled; pass a profile object for any other skill. Formulas, profile format, scenarios and the data patch are described in [docs/rotation.md](docs/rotation.md).

## Limitations

- The PoB GUI opens saved builds but shows neither rotations nor the effects of the data patch.
- Timeless jewels are not calculated: the headless engine cannot read their data.
- The engine makes no network requests: no import by link, no trade search.
- PoB has no unique axes, claws or flails, and only some unique swords and daggers. `search_items` says when a type has none; equip missing ones as item text.
- PoB 0.26.0 renamed many sword bases. Swords with an old base name disappear when an older build is loaded.

## Versions

Server, plugin and skills share one version, with a git tag `vX.Y.Z`. `engine_info` returns it as `serverVersion`; [CHANGELOG.md](CHANGELOG.md) lists the changes.

- **Minor**: new features, changed numbers or a new pinned PoB release.
- **Patch**: fixes, including corrections to the skills.

Versions 0.x do not promise backward compatibility. How a version is made: [CONTRIBUTING.md](CONTRIBUTING.md).

## Development

```
git clone https://github.com/svitkovsergey/pobpoe2mcp
cd pobpoe2mcp
uv run python tests/setup_checks.py
uv run python tests/verify.py
uv run python tests/mcp_handshake.py
uv run python tests/cyclone_checks.py
uv run python tests/skill_checks.py
uv run python tests/search_checks.py
uv run python tests/progression_checks.py
uv run python tests/support_checks.py
uv run python tests/tree_checks.py
uv run python tests/atlas_checks.py
```

The numbers in the tests are those of PoB 0.27.0. `atlas_checks.py` needs neither PoB nor a network.

## License

[MIT](LICENSE). Path of Building is a separate MIT-licensed project by the Path of Building Community and is not included here; see [NOTICE](NOTICE). Not affiliated with Grinding Gear Games.
