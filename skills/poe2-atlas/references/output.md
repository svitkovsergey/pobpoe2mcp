# Deliverables

One folder per plan. Final decisions and a short "why" only: no course of the research, no rejected drafts.

| File | Contents |
|---|---|
| `plan.json` | The plan, [checked](data.md#plan) |
| `index.html` | The page |
| `README.md` | The summary in the player's language, one screen |

## Page

`render` provides the trees, the ordered list, the search, the steps, the game version and the legal notice. The plan provides the words:

| Field | Write |
|---|---|
| `title` | The farmed content, such as "Atlas: Delirium, Abyss, Ritual" |
| `summary` | Two to four sentences: for whom, what the plan decides, what drives the frequency |
| `note` of a tree | When to run it, and what its requirements mean for the order |
| `notes` of nodes | One sentence for each node that carries the plan, every choice node that matters, and each open choice. Not a repetition of the node text |
| `stages` | Two to four per tree, named after what the player reaches: "After the Gateway" |
| `sections` | See below |
| `sources` | Guides and data behind the decisions, with the date |
| `search` | Optional, for a hosted page: what it is and other words to find it by. Written as `<meta name="claude:search">` |

Keep the names of nodes, items, tablets, monsters and mechanics in English in all of these texts and in the README. `render` shows the node texts in English too, see [`game_lang`](data.md#plan).

Sections, in this order, each only if it has content:

1. **Where to start**: order of the content, where its points come from, what cannot be undone.
2. **Tablets and waystones**: a table with the start, the steady state and the specialised setup.
3. **Tablet modifiers** worth looking for, by mechanic.
4. **Atlas Master**.
5. **What the plan does not know**: unknown chances, conflicting sources, options that may be out of date.

Mark a recommendation that is your inference as such. Name the source where guides disagree.

## README.md

1. The request and the assumptions, game version, date.
2. Order of the trees, and the first 10 to 15 points of the core and of the first mechanic, by name.
3. The options that matter, one line each with the reason.
4. Tablets for the start and the steady state.
5. What is uncertain and what to check in the game.

## Sharing

The page embeds art and texts of Grinding Gear Games. It is for personal, non-commercial use and carries the notice that GGG asks for. Do not remove the notice, and do not make the page public; a private artifact for the user is fine.
