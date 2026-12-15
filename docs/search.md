# Comparing and searching

## compare_variants

Measures a list of changes in one call. Each variant is applied to the loaded build on its own, with the same checks as the normal tools, and undone afterwards: the build stays as it is. The numbers equal those of `equip_item`, `set_config` and so on followed by `rotation_dps` and `get_stats`.

```json
{"profile": "cyclone", "scenarios": ["boss_opening", "clear"], "surface": "shocked", "variants": [
  {"name": "Brutality", "supports": [{"replace": "Heft", "with": "Brutality II"}]},
  {"name": "Headhunter", "items": {"Belt": "Headhunter, Heavy Belt"}},
  {"name": "no Shock", "config": {"conditionEnemyShocked": false}},
  {"name": "other branch", "nodes": {"remove": [12345], "add": ["Heavy Weaponry"]}}]}
```

| Variant field | Meaning |
|---|---|
| `supports` | List of `{"group": …, "replace": …, "with": …}`. `group` is the socket group index of `get_skills`, by default the main group. Without `replace` the gem is added, without `with` it is removed. A new gem has its highest natural level and quality 0 |
| `items` | Slot → item text, name of a unique, or `none` |
| `config` | Config options. They also win over the scenario |
| `nodes` | `remove` and `add`, lists as in `dealloc_nodes` and `alloc_nodes`; new attribute nodes give Strength |

| Argument | Meaning |
|---|---|
| `profile`, `scenarios`, `surface` | As in [`rotation_dps`](rotation.md); the value is `rotationAverageDps` of each scenario. `surface` applies to all of them, also to the pessimistic ones: measure those in a separate call without it |
| `rotation_args` | Other arguments of `rotation_dps`, such as `uptime` or `extra_more` |
| `rank_stat` | Without a profile: the PoB output value to compare, by default `TotalDPS` |
| `stats` | PoB output values shown for each row, by default Life, TotalEHP and the resistances |

The result has the `base` row and the variants, best first by the first scenario: `values`, `changePercent`, `stats`, `unsupportedMods` and the `warnings` that the base does not have. Variants that could not be applied are in `failed`; they do not stop the rest.

A variant takes 0.2 to 0.3 s, and 0.05 s more for each further scenario. One call must end within `POB_MCP_TIMEOUT`.

## optimize_tree

Improves the passive tree of the loaded build: it removes weak branches and spends the points elsewhere. The build changes only with `apply=true`.

```json
{"profile": "cyclone", "scenario": "boss_opening", "surface": "shocked", "required": ["Giant's Blood"], "floors": {"Life": 3000}, "seed": 1}
```

| Argument | Meaning |
|---|---|
| `profile`, `scenario`, `surface`, `rotation_args` | Damage is `rotationAverageDps` of this [`rotation_dps`](rotation.md) call |
| `stat` | Without a profile: the PoB output value that counts as damage, by default `TotalDPS`. `FullDPS` is not supported, also not in `weights` and `floors` |
| `weights` | The score is the sum of weight × ln(value). Default `{"damage": 1, "Life": 0.3, "TotalEHP": 0.3}`: 1% damage is worth 3.3% Life. Any PoB output value can be added, such as `PhysicalMaximumHitTaken` |
| `points` | Size of the tree, counted as `points.used` in `get_tree`; by default the points available at the level. A smaller number first drops the least useful branches, for an earlier stage |
| `required`, `forbidden` | Passives by id or name |
| `floors` | `{PoB output value: minimum}`. The four resistances of the loaded build are always floors; pass a value to change one |
| `evaluations` | Length of the search in calculator passes, 3,000 to 30,000, by default 12,000. A pass takes 5 to 6 ms, so the default takes 60 to 80 s |
| `seed` | Another seed, another search. The same call gives the same tree |

Attribute requirements and Spirit are always kept. A floor or requirement that the search cannot meet is in `unmet`.

The result has `before` and `after`, equal to what `rotation_dps` and `get_stats` show for these trees, and `branches`: each connected group of added or removed passives with what it adds to the new tree. For a removed branch it is what the branch would add if it came back for extra points. If `points`, `required` or `forbidden` changed the tree first, `start` shows the tree the search began with; `after` never scores lower.

Method: the search removes the weakest branches and refills the points greedily, then swaps random branches by simulated annealing, then repeats the first step. To save time, most passes measure only the first part of the skill. Every accepted result is measured with the whole rotation. A passive that helps only another part shows no gain in those passes: it is never added and is dropped first when `points` shrinks the tree. Pass it in `required`.

### What to expect

- It polishes a tree, it does not design one. From an empty tree it does not reach the score of a finished build. Start from a good ladder tree.
- Expect about 1% on a well-tuned tree and more on a tree tuned for other targets. Part of that gain can come from lost Life and EHP: set `weights` and `floors` for what the build needs.
- Different seeds give different trees. Five runs at most; more time does not help much.
- It trusts PoB. It takes keystones and notables whose drawback or condition PoB ignores or the config grants, such as "if you haven't been Hit Recently", or whose effect PoB overrates. Check the game text of every added passive that gives more than 3%, and put the doubtful ones into `forbidden`.
- It knows only `weights` and `floors`. Without floors it trades away Life, EHP and the recovery that pays for the skill. Give floors for Life, `PhysicalMaximumHitTaken`, movement speed, the resistances and the recovery, such as `LifeLeechGainRate` for a skill paid with Life.
- The search passes use the scenario's averages of the loaded build. A passive that changes one of them, such as Rage on hit for `opening_s`, is not seen: measure those with `compare_variants`.
- Report a gain only after these checks, not the raw result of the search.
- Weapon set passives, "choose one" passives, ascendancy, jewels and unused jewel sockets stay as they are.
