---
name: poe2-build
description: Plan and calculate a Path of Exile 2 build, from meta research to Path of Building import codes. Takes a class and a main skill or archetype, reads the poe.ninja PoE2 ladder and the latest patch notes, measures every choice in the real Path of Building engine through the "pob" MCP server, audits the result for inflated numbers, and delivers a layout for each level stage, three gear sets with bases and stat priorities per slot, unique item advice, import codes and a build page. Use it whenever the user wants to make, theorycraft, optimise, compare, level or sanity-check a PoE2 build, asks for the best supports, passive tree, ascendancy, uniques or realistic DPS for a PoE2 skill, or wants PoB codes, even if they never say "Path of Building". Not for Path of Exile 1.
argument-hint: "<class> <main skill or archetype> [league, ascendancy, budget, priorities, stages]"
---

# Path of Exile 2 build planner

Turn "class + main skill" into a build whose every number was measured in Path of Building (PoB) and whose every weak spot is named. Players will spend real time and currency on the result, so a lower number that holds in the game beats a higher one that does not.

Take the request from the arguments given with the skill or from the user's message.

## Who does what

The session that runs this skill is the orchestrator. It talks to the user, checks the engine, plans, hands out the work, checks the reports and writes the final message. If it can delegate, it reads no source pages and runs no calculations itself.

| Work | Worker | Returns in the build folder |
|---|---|---|
| Meta; patches and PoB (section 3) | Two, in parallel | `research_meta.md` and `research_patch.md`; you merge them into `research.md` |
| Review of the data | One that did not collect it | Findings; you correct `research.md` |
| Calculation (sections 4 and 5) | One, the only user of the engine from the baseline to the verification | Builds, `baseline.xml`, `profile.json`, `measurements.md`, `control.json` |
| Review of the calculation | One that did not calculate | Findings; the calculation worker fixes them |
| Layouts and build page (section 6) | One, after the verification | `.md` files, `index.html` |
| Verified-claims gate (section 6) | One that did not write the deliverables | Claims kept, tagged or deleted; unbacked claims for the calculation worker |

Use what the environment offers, in this order:

1. **Separate sessions**, if you have a tool to start them, for the calculation and the page: they run long, and the user may want to watch or step in.
2. **Subagents** for the research and the reviews, and for everything if there are no separate sessions.
3. **Neither**: do the same steps one after another. Do each review as a separate pass that starts from the sources or files, not from memory.

A worker knows only its brief. Give it the request, the absolute paths of the build folder and of the reference files to read, the input files, and what counts as done. Workers cannot ask the user, so they return open decisions to you. A reviewer does not get the author's conclusions. Each report is short: what was done, the main numbers, what was not confirmed, what the user has to decide. Details stay in the files.

## 1. Input

**Class** and **main skill (gem) or archetype** are required. If either is missing, ask for exactly that and wait.

For everything else take the default, state it in one line, and go on. Ask only if the answer would change the build itself and the request gives no hint, for example "cheap" together with a build that depends on a rare unique.

| Input | Default |
|---|---|
| League | The current trade challenge league. If the requested league has too little ladder data, use the challenge league's meta and say so |
| Ascendancy | Do not ask. Compare the candidates by calculation (section 4) |
| Budget | Three gear sets: starter, realistic, ceiling. Realistic is the main one |
| Priorities | Damage, then speed, then survivability, with minimum defences that must not be traded for damage |
| Final level | 95, or the level the user names. Drop the stages above it and use that level in file names (`final_90`) |
| Stages | Full builds at 60, 75, 80, 90 and the final level, each once. Check the [campaign route](references/progression.md) up to the first full build |
| Language of the deliverables | The user's. Keep game terms in English |

**Narrow requests.** For a question about one choice (supports, anoint, a unique, a DPS check) or a pasted build, do only what it needs: check the engine, load the build or build the consensus, model the skill, measure the choice in the four profiles, and run the audit checklist on the result. Read the class and skill from a pasted build. For a [guide comparison](references/research.md#comparing-a-supplied-guide) or a [leveling correction](references/progression.md), test the affected choices. Offer the full plan at the end.

## 2. Check the engine

Call `engine_info` of the `pob` MCP server. This skill uses the bare tool names; your client may add a prefix, in Claude Code for example `mcp__plugin_pobpoe2mcp_pob__<tool>` with the plugin and `mcp__pob__<tool>` with the server alone. If your tools are loaded on demand, search for them before deciding that they are missing.

| Answer | Do |
|---|---|
| Version data | Note `serverVersion`, `pobVersion`, `latestTreeVersion`, `dataPatch` and `pobDir` for the report, then check that PoB is current (below) |
| "Path of Building is being prepared" | The server is downloading the PoB release (about 500 MB, first start only). Tell the user, start on the research and call again later. If they do not want the download, stop and tell them to disable the `pob` server or its plugin |
| Another error | Quote it. The server needs Windows x64, uv and Git; the [README](https://github.com/svitkovsergey/pobpoe2mcp#install) has the setup |
| Data, but no `compare_variants` or `optimize_tree` tool | An old server. Ask the user to update it ([README](https://github.com/svitkovsergey/pobpoe2mcp#update)) and restart |
| No such tools | Ask the user to install or enable the `pob` server ([README](https://github.com/svitkovsergey/pobpoe2mcp#install)) and restart the session |

**Command line.** Some steps need `pob-cli`. Run it from the same source as the `pob` server:

```
uvx --from "<source>" pob-cli --pob-dir "<pobDir>" <command>
```

`<source>` is the `--from` value of the `pob` server entry; with the Claude Code plugin, it is the plugin folder, two levels above this skill's folder. If you cannot find it, use `git+https://github.com/svitkovsergey/pobpoe2mcp@v<serverVersion>` and say so in the report. `<pobDir>` is `pobDir` of `engine_info`. Always pass it, except for `setup`. If a sandbox blocks the command, ask the user to allow it.

**Always calculate on the latest PoB release.** Compare `pobVersion` with `tag_name` of `https://api.github.com/repos/PathOfBuildingCommunity/PathOfBuilding-PoE2/releases/latest`, which lists final releases only. If the check fails, say so in the report. If a newer release exists, tell the user and switch before calculating:

1. Download it: `pob-cli setup --version X.Y.Z` (`tag_name` without the `v`). The server checks the archive against the SHA-256 that GitHub publishes for the release. If there is none, it stops; use `--sha256` only with a checksum from the PoB project, never one computed from the downloaded file.
2. Test it with the `pobDir` that setup prints: `pob-cli --pob-dir "<pobDir>" info`. It must start. Compare `dataPatch`: steps listed under `skipped` are native now.
3. Write the request and the stated defaults to `request.md` in the build folder. Ask the user to set `POB_VERSION` to `X.Y.Z` in the `env` of the `pob` server entry (with the Claude Code plugin: in `env` of `settings.json`), to remove `POB_DIR` if it is set, and to start a new session with "continue the build in <folder>". There, read `request.md`, confirm the switch with `engine_info`, and go on with section 3. If the user does not switch, go on with the current release and name it next to the headline numbers.

If the new release does not start or calculates obviously wrong, stay on the last version that works, quote the error, and write next to the headline numbers that they come from an older PoB. Never mix numbers of two versions.

Install or download anything else only after the user agrees, and never edit PoB's files. Use final PoB releases only: development builds change daily, and nobody can reproduce their numbers. Without a working engine there is no calculation; offer the research alone instead of estimating DPS by hand.

## 3. Research

Read [references/research.md](references/research.md). Finish both parts and their review before calculating:

- **Meta**: poe.ninja PoE2 snapshot for the class and skill, with share, ascendancies, support gems, items by slot, median defences and reference characters.
- **Game and tool version**: PoE2 patch notes and hotfixes up to today, the latest PoB-PoE2 release, what changed for this skill, and whether PoB calculates it natively.

**Check which game every source covers.** Path of Exile 1 has gems, uniques and keystones with the same names and different numbers. Take numbers only from `poe.ninja/poe2/…`, `poe2db.tw`, PoE2 patch notes and the `PathOfBuilding-PoE2` repository, and look at the content as well as the address. A guide that does not state the game and the patch is not evidence. For every source in the report, state the game, patch and snapshot date.

Without any web access, ask the user once for the import codes of 2–5 good characters and the current game patch. Take game data from PoB only, mark the meta and the patch "not verified" next to the headline, and go on.

**Review the data** (required, one round): an independent reviewer checks it against the sources, as described in [references/research.md](references/research.md#review). A number that is not confirmed does not enter the calculation.

## 4. Calculate

Read [references/calculation.md](references/calculation.md) first; it has the workflow and the traps that silently give wrong numbers.

1. **Model the skill** as a profile for `rotation_dps` ([references/rotation-profiles.md](references/rotation-profiles.md)), also if PoB adds the skill up: then every comparison runs in the same four scenarios.
2. **Define the profiles** before comparing anything: *boss* (average of the first 20 s, the headline), *long fight* (the same boss once Rage and other fight-long buffs are built up), *clear* and *pessimistic*. Do not change them in the middle of a comparison.
3. **Baseline**: build the ladder consensus and save it. State all gains relative to it.
4. **Optimise by measurement**: ascendancy, support gems, Spirit, weapon base, uniques, runes, jewels, permanent campaign choices, anoint, the tree, then defence and utility. Change one thing, measure, keep or revert, log. No measurement, no claim. Every search has a [limit](references/calculation.md#limits): five attempts at most, then take the best and go on.
5. **Audit** with [references/audit.md](references/audit.md). A result that looks very good needs it most.
6. **Gear sets and stages**: the optimised build is the realistic set. Derive the starter and ceiling sets and one build per stage from it, and run the item, campaign and recovery checks of the audit on each. Measure the [mod priorities](references/calculation.md#gear-sets) of each set. Check the [route from the class start](references/progression.md) before freezing the trees. A second scheme gets the same steps only if the [rule for schemes](references/calculation.md#gear-sets) allows it.
7. **Leveling**: skill gems and supports in order for each level bracket, and budget uniques verified for this build ([references/leveling-section.md](references/leveling-section.md)).

Call `save_build` after every accepted step, with an absolute path: the server does not know your working directory. The engine holds one build in memory and loses it on a restart. Subagents may share it with you, so only one worker at a time may use the MCP server; parallel calculations need their own `pob-cli` process.

## 5. Review and verify

**Review the calculation** (required, one round): an independent reviewer checks the saved files, as described in [references/audit.md](references/audit.md#review). Fix the findings once, then verify.

**Verify in a fresh process.** A long session can hide state that is not in the files. Write the verification script described in [references/audit.md](references/audit.md) and run it from the build folder in a new engine process:

```
uvx --from "<source>" pob-cli --pob-dir "<pobDir>" run control.json --out control_out.json --quiet
```

For the delivered builds publish only numbers that this run reproduces. Comparisons come from `measurements.md`.

## 6. Deliver

Read [references/output.md](references/output.md) for files, sections and the build page. The result is complete when it has:

- [ ] a summary with versions, sources, main table, all assumptions with their sensitivity, and what still needs checking in the game
- [ ] `.md`, `.xml` and `.pob.txt` for every stage, and `.xml` and `.pob.txt` for every gear set; each `.md` explains "How it works" and "Why"
- [ ] every `.pob.txt` passed `check_route.lua` at its level and `check_supports.lua`
- [ ] for every skill of the final build, ascendancy, Spirit and triggered skills included, its supports in [socketing order](references/output.md#support-order), each with a why, and a reason for any empty socket
- [ ] a short campaign plan with a connected allocation order, the [Leveling section](references/leveling-section.md) and any refunds
- [ ] a measurement log, and the results of both reviews
- [ ] unique item recommendations, measured against a rare in the same slot
- [ ] [gear recommendations](references/output.md#gear-recommendations) for each gear set
- [ ] permanent campaign choices: act, quest, what to take, one measured number
- [ ] a plain list, in the `.md` files, of what PoB does not calculate, and what the user will see differently in the PoB app
- [ ] a short build page: final decisions, final numbers, a short measured comparison for each choice, import codes and sources. It is always a local `index.html`; if you are Claude and have an artifact tool, also publish it as a private artifact

**Check every tree before export.** Load each stage and gear set at its level, then run [check_route.lua](scripts/check_route.lua) through `eval_lua` in `pob-cli run` ([how](references/progression.md#check-every-tree)). It fails if an allocated node is not connected to the class start, if ordinary or weapon set points exceed what the level gives, or on a `Passive tree` warning. Deliver no code that fails it: fix the tree, check again, then export. In the same run, [check_supports.lua](scripts/check_supports.lua) fails on a skill with empty support sockets and no reason ([Support order](references/calculation.md#support-order)).

**Verified claims only.** Before delivering, pass the [verified-claims gate](references/audit.md#verified-claims).

In the final message give the boss, long fight, clear and pessimistic numbers of the realistic set together, the biggest assumption behind them, the page (the artifact link, otherwise the absolute path of `index.html`), and where the files are.

## Example

[references/example-cyclone-duelist.md](references/example-cyclone-duelist.md) is a complete run for a Cyclone Duelist. Read it for the expected depth, or when a step is unclear. Do not reuse its versions, numbers, items or assumptions for another build.
