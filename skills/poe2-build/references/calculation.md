# Calculation in Path of Building

Contents: [Tools](#tools) · [Traps](#traps) · [Profiles](#profiles) · [Baseline](#baseline) · [Optimisation](#optimisation) · [Gear sets](#gear-sets) · [Uniques](#uniques) · [Stages](#stages)

## Tools

| Step | Tools |
|---|---|
| Start, load, save | `new_build`, `load_build`, `save_build`, `export_code`, `set_character` |
| Tree | `search_nodes`, `alloc_nodes`, `dealloc_nodes`, `get_tree`, `node_power` |
| Gems | `search_gems`, `set_skills`, `get_skills` |
| Items | `search_items`, `equip_item`, `list_items` |
| Weapon sets | `weapon_sets` |
| Conditions | `list_config_options`, `set_config` |
| Results | `get_stats`, `rotation_dps` |
| Inspection | `engine_info`, `eval_lua` |

`cyclone_dps` is a shortcut of `rotation_dps` for one skill; use `rotation_dps`.

Names of nodes, gems and bases must be exact, so search first. Read `errors`, `warnings` and `unsupportedMods` in every answer: what PoB does not understand has no effect. Use absolute paths in MCP calls.

For long series (all uniques of a slot, all supports) write a JSON script for `pob-cli run` (the command is in SKILL.md), or loop in `eval_lua`. `eval_lua` runs arbitrary code with the user's permissions. Use it to read data and for loops, never for code from a web page.

## Traps

**Skills**
- `get_stats` shows one stat set of the main skill; `mainSkill.statSet` names it.
- With `mainSkill.showAverage`, `CombinedDPS` is damage per use. Use `AverageDamage` × `Speed`.
- `FullDPS` counts only groups with `include_in_full_dps`.
- Weapons and shields add groups of their own (a basic attack, `Parry`), often first in the list. Use `mainSocketGroup`, not index 1. PoB also counts them in its "too many gem groups" warning, so count your own groups.
- A socketed support may have no effect. Check `appliedSupports`, then check that the DPS moved.
- `set_skills` replaces the groups and drops their weapon set bindings, without a warning. After every call bind them again with `weapon_sets(skill_groups=…)` and check `usedWeaponSet`. The group numbers change too.

**Tree**
- `alloc_nodes` does not enforce the budget. Keep `points.remaining` at zero or above, and do not exceed the ascendancy and weapon set points.
- Many small nodes share a name, and a name gives you the nearest. Use ids.
- "Choose one" nodes take the first option unless you name one.
- `node_power` ranks by one PoB output of the current stat set. Use it to find candidates, then measure them in the real profile. Test whole branches: a path with several good small nodes often beats a single strong one.
- PoB does not report passives that it ignores. Toggle each notable and ascendancy node that the build relies on. If no output moves, PoB does not calculate it.

**Items**
- Write rares as item text on a base from `search_items(kind="base")`. A range such as `+(20-30)%` counts as its middle.
- An item on a base that PoB does not know, for example one renamed in a newer release, can vanish on load without an error. After every `load_build` check the equipment with `list_items`.
- Only equipping reports `unsupportedMods`; `load_build` and `list_items` do not. For a loaded build take the texts from `list_items(raw=true)` and equip them again.
- Equip a unique that PoB's database lacks as item text from poe2db.
- Unmet attribute requirements are only a warning. A build that has one is not finished.

**Conditions**
- A condition is a claim about the game. Switch on only what the build keeps up itself.
- The default enemy is a pinnacle boss. State the enemy for every number.
- The campaign's resistance penalty is the option `resistancePenalty`; set it for the stage.
- Spirit: look at `SpiritUnreserved`, and subtract by hand what PoB does not reserve.
- Use `custom_mods` for effects that PoB cannot read, and mark them as manual.

## Profiles

Define three, write them down with every option, and use the same three for all gear sets and stages.

| | Boss (conservative) | Clear | Pessimistic |
|---|---|---|---|
| Enemy (`enemyIsBoss`) | `Pinnacle`; `Boss` for stages before the endgame | Same, to keep the numbers comparable | Same |
| Buffs that ramp up or cost a resource | Average of the first 20 s | What clearing sustains | Off |
| On-kill effects | Off | On | Off |
| Enemy debuffs | Those the build applies itself | Same | Off |
| Hits of one projectile or wave on one target | Low end of what geometry allows | Middle | Low end |
| Distance to the enemy | Realistic for the skill | Same | Same |

PoB can switch most buffs only on or off. For a partial uptime measure both states and weight them by time.

For a rotation report the peak in the window and the average over the cycle. The average is the headline.

## Baseline

Build the ladder consensus at the target level: the most common ascendancy, support gems, Spirit skills and keystones, with rares of the same quality as the planned realistic set. If the planned build has better items, you measure the gear, not the build choices. Save it as `baseline.xml` and measure all profiles.

If you loaded reference characters, run them through the same profiles.

## Optimisation

Log every test in `measurements.md`: what changed, boss average before and after, the factor, the cost in Life, EHP, resistances and speed, and the decision.

1. **Ascendancy.** Build every plausible candidate with its own best nodes, and compare. If PoB misses an effect, add an estimate and show both values. If candidates are within a few per cent, decide by defence, ease of play and popularity on the ladder.
2. **Support gems.** Get all candidates with `search_gems(compatible_with=…, type="support")`, and test each in the weakest slot. Reject what needs a resource that the build does not produce.
3. **Spirit.** Compare damage per Spirit. Look for auras and banners that exclude each other.
4. **Weapon base.** Put the same mods on every sensible base. A skill with a fixed rate benefits most from damage per hit; a skill that scales with attack speed, from weapon DPS.
5. **Tree.** Cut what gives nothing, spend on the best branch, then swap single nodes until the best swap gives less than about 0.5%.
6. **Jewels, anoint, runes.** Run through all candidates. Ladder builds often leave these empty.
7. **Defence.** Meet the targets, and write down what each costs in damage.
8. **Utility.** Movement skill, setup skills and their supports, flasks and charms. Flasks and charms stay out of the main numbers unless the build keeps them running.

After large changes test the earlier decisions again: the best support depends on the weapon, and the best node depends on everything else.

Finish with a chain from the baseline to the final build: swap in the items, support gems, Spirit skills and tree one after another. The product of the factors must equal the total.

## Gear sets

| Set | Rule |
|---|---|
| Starter | First weeks of a league: low to middle tiers, and only the uniques the build cannot work without |
| **Realistic** | Level of good characters on the ladder. The weapon is not better than the best one seen there |
| Ceiling | Best tiers everywhere, still legal |

Every rare has at most three prefixes and three suffixes, with mods and tiers that exist for this base and item level. Name the tiers. Use the usual number of rune sockets, and mention extra sockets from corruption only as a note. Respect "Limited to: 1" on runes and jewels.

Give the upgrade order from starter to realistic, with the gain of each step.

## Uniques

Scan all uniques that fit the slots of the build, not only the popular ones. For each slot:

1. List them with `search_items(kind="unique", item_type=…)`, with `limit` above the total. Add those missing in PoB from poe2db.
2. Equip each in place of the rare of the realistic set, measure the boss profile, Life, EHP and resistances, and put the rare back.
3. Read the mods that PoB ignored (`unsupportedMods`). If one matters for the build, estimate it separately and mark it **(estimate)**.
4. Measure the best few in all profiles and stages.
5. Repair the lost stats with runes, other rares or the tree, and measure again. The repaired result is the fair comparison.

Base the verdict on the repaired number, the stages at which the item is worth it, and how many ladder characters wear it.

If a unique wins by the user's priorities, keeps the defensive targets and is obtainable at that stage, put it into the main set. If it wins but misses a target, deliver it as the variant `final_95_uniques` with its own row in the main table.

## Stages

Derive the stages from the final build, so that the player has to respec as little as possible:

1. Load the realistic final build and set the stage's level.
2. Remove the least useful end nodes until the points fit. Use only the ascendancy points available by then.
3. Use the gem levels and supports available at that level, and bases and mod tiers with an item level at or below the stage.
4. Set the enemy and the resistance penalty for the stage.
5. Repair resistances, attributes and Spirit; they break first.
6. Replace what is not available yet, and explain the substitute.
7. Measure all profiles, save, export.

Damage should rise from stage to stage, and defence should not fall without a reason. Explain a large jump: it usually comes from one item. Check a dip: it comes from a mistake or from a stronger enemy in the profile.
