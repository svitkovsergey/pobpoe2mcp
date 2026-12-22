---
name: poe2-atlas
description: Plan the endgame atlas passive trees of Path of Exile 2 for the content a player wants to farm. Takes preferences such as "Delirium, Abyss and Ritual as often as possible" and how far the atlas is, loads the current tree data, and delivers the allocation order of each atlas tree, the option for every choice node, tablet and waystone advice, and an interactive HTML page that shows the trees with the in-game art. Use it whenever the user asks about the PoE2 atlas tree, atlas passives or atlas points, which atlas nodes to take first, how to get more Delirium, Abyss, Ritual, Breach, Expedition, Atziri's Temple, Shrines or bosses in maps, or which tablets to use for a farming strategy, even if they never say "atlas tree". Not for character builds or passive trees (poe2-build) and not for Path of Exile 1.
argument-hint: "<content to farm, in order of priority> [points or progress, language]"
---

# Path of Exile 2 atlas planner

Turn "I want to farm X, Y and Z" into an order in which to spend atlas points, checked against the current game data, and a page that shows it.

Take the request from the arguments given with the skill or from the user's message.

**What there is to decide.** Each mechanic has its own tree and its own points, and every tree can be filled completely. So no mechanic takes points from another, and the plan decides:

1. which content to run first;
2. the order of nodes in each tree, because ordinary nodes cannot be refunded;
3. the option in each choice node;
4. what no tree gives: tablets, waystone modifiers, the Atlas Master. They set how often a mechanic appears, so a plan without them misses the request.

## Who does what

The session that runs this skill talks to the user, makes the decisions and writes the final message. If it can delegate, hand out these two:

| Work | Worker | Returns |
|---|---|---|
| Check of the mechanics reference against patch notes and current guides (section 2), if needed | One | What changed, with links and dates |
| Review of the finished plan and page (section 5) | One that did not write them | Findings; you fix them |

Without workers, do both yourself as separate passes. A worker knows only its brief: give it the request, absolute paths and what counts as done.

## 1. Input

Only the **content to farm** is required. If it is missing, ask for exactly that. For everything else take the default and state it in one line.

| Input | Default |
|---|---|
| Priority | The order in which the user names the mechanics |
| Progress | A fresh atlas. If the user names allocated nodes, plan from there. If they give only a number of spent points, ask which nodes they took |
| Strength of the character | Average: rarity and frequency first, options that make monsters harder later |
| Language of the deliverables | The user's. Game terms and node texts stay in English; `game_lang` in the plan changes the node texts |

If the user asks for content that PoE2 does not have, such as Delve, say so and offer the [closest match](references/mechanics.md#not-in-poe2).

**Narrow requests.** For one question ("which option in Lord of the Pit?"), load the data, answer from the node text and the reference, and offer the full plan.

## 2. Load the data

The commands need [uv](https://docs.astral.sh/uv/) and run from this skill's folder, so give plan and page as absolute paths. All commands and formats: [data.md](references/data.md).

```
uv run scripts/atlas.py fetch --lang <code>
uv run scripts/atlas.py list
```

- `fetch` prints the game version and how many options it could not confirm; `list` marks them. If a source is unreachable, it says which one and leaves the cache as it was: go on with the cached version and name its date in the report. Without a cache, tell the user and stop.
- Compare the game version with the one in [mechanics.md](references/mechanics.md). If it differs, read the patch notes in between and at least one current guide per requested mechanic before you rely on the reference. For Breach, Expedition and Atziri's Temple read a current guide in any case. The node texts from `list` always win over the reference.

## 3. Decide

Read [mechanics.md](references/mechanics.md), then print the trees you need: `list <tree> --type notable,choice`.

1. **Trees.** The core, and one tree per requested mechanic that has one, in the order in which to run them. Shrines, Strongboxes, Essences, Azmeri Spirits, Rogue Exiles, Summoning Circles and map bosses are in the core: take their nodes as targets there. Leave the others out, unless the player will meet that content anyway.
2. **Targets.** For each tree, the notables and choice nodes in the order of their value for this player. A node with a requirement (`Requires …`) or an area level (`Applies to …`) belongs after the point where the player gets there. `route` adds the connecting nodes and fills up the rest.
3. **Options.** One for every choice node in the plan. Prefer the option that serves the request, such as more encounters over more loot when the user asks for "as often as possible". If nothing speaks for an option, pick one and say in the note that the choice is open.
4. **Synergies.** Core content that a requested tree builds on comes earlier: see [Synergies](references/mechanics.md#synergies).
5. **Beyond the tree.** Tablets and their modifiers, waystone tier and modifiers, Atlas Master: at the start and in the steady state.

Do not invent numbers. What the reference marks as unknown stays unknown in the plan.

## 4. Write, check, render

Write `plan.json` ([format](references/data.md#plan)) into `atlas/<short-name>/` in the user's project, or where the user wants it. If the folder holds a plan, take a new name.

```
uv run scripts/atlas.py route <plan.json>
uv run scripts/atlas.py render <plan.json> -o <index.html>
```

`route` turns the targets into a complete order and validates it. Read its report: the step at which each requirement first appears must fit the player's progress. If a node sits badly, change the targets and run it again. Then set the `stages` and notes and run `route` once more. `render` refuses a plan with errors.

Then write `README.md`, the summary, into the same folder. What it and the page contain: [output.md](references/output.md).

## 5. Check the result

- `validate` reports no error, and you can explain every warning.
- Every option and note agrees with the node text of this version.
- Open the page if you have a browser: all trees are drawn, the tooltip of a choice node shows the chosen option, the steps work, and it is usable at phone width. Say what you could not check.

## 6. Final message

In the user's language, at most a screen: what to run first, the first ten to fifteen points of the core and of the first mechanic, the options that matter, the tablets, what is uncertain, and the path of the page. The rest is on the page.

The page contains art and texts of Grinding Gear Games for personal, non-commercial use. Do not make it public or commit it to a public repository; if the user wants to share it, point this out. If you are Claude and have an artifact tool, also publish it as a private artifact.
