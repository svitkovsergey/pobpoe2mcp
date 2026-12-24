# Calculation in Path of Building

Contents: [Tools](#tools) · [Traps](#traps) · [Profiles](#profiles) · [Baseline](#baseline) · [Optimisation](#optimisation) · [Support order](#support-order) · [Limits](#limits) · [Campaign choices](#campaign-choices) · [Gear sets](#gear-sets) · [Uniques](#uniques) · [Stages](#stages)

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
| Comparison, tree search | `compare_variants`, `optimize_tree` |
| Inspection | `engine_info`; `eval_lua` only in `pob-cli` |

Do not use `cyclone_dps`: it has no scenarios.

Names of nodes, gems and bases must be exact, so search first. Read `errors`, `warnings` and `unsupportedMods` in every answer: what PoB does not understand has no effect. A tool error changes nothing; `alloc_nodes` and `dealloc_nodes` still apply the nodes that `errors` does not list. Use absolute paths in MCP calls.

For long series (all uniques of a slot, all supports, runes, anoints) use `compare_variants`: one call, up to about 100 variants, and the build stays as it is. It also lists the `unsupportedMods` and new warnings of each variant. Measure the pessimistic profile in a separate call without `surface`. For what it cannot do, write a JSON script for `pob-cli run` ([the command](../SKILL.md#2-check-the-engine)). Its `eval_lua` runs arbitrary code with the user's permissions: use it to read data and for loops, never for code from a web page.

## Traps

**Skills**
- `get_stats` shows one stat set of the main skill; `mainSkill.statSet` names it.
- With `mainSkill.showAverage`, `CombinedDPS` is damage per use. Use `AverageDamage` × `Speed`.
- `FullDPS` counts only groups with `include_in_full_dps`.
- Weapons and shields add groups of their own (a basic attack, `Parry`), often first in the list. Use `mainSocketGroup`, not index 1. PoB also counts them in its "too many gem groups" warning, so count your own groups.
- A socketed support may have no effect. Check `appliedSupports`, then check that the DPS moved.
- `search_gems(compatible_with=…)` also returns supports that the patch removed. Test only those that exist.
- `set_skills` replaces the groups and drops their weapon set bindings, without a warning. After every call bind them again with `weapon_sets(skill_groups=…)` and check `usedWeaponSet`. The group numbers change too.

**Tree**
- `alloc_nodes` does not enforce the budget. Keep `points.remaining` at zero or above, and do not exceed the ascendancy and weapon set points. `availableAtLevel` includes the quest points PoB expects at this level ([Campaign choices](#campaign-choices)). Only as many points as `weaponSetMax` can go into weapon sets; a node in set 1 and a node in set 2 then share one point.
- Many small nodes share a name, and a name gives you the nearest. Use ids.
- Some "choose one" nodes take the first option unless you name one. Others stay empty until you allocate an option behind them; `warnings` names them.
- A Master at Arms Weapon Mastery belongs to one weapon set: allocate it with `weapon_set`, one per set.
- `node_power` ranks by one PoB output of the current stat set. Use it to find candidates, then measure them in the real profile. Test whole branches: a path with several good small nodes often beats a single strong one.
- If `load_build` warns about an old passive tree version, the loaded tree may not match the current one: check its nodes before you copy them.
- PoB does not report passives that it ignores. Toggle each notable and ascendancy node that the build relies on. If no output moves, PoB does not calculate it. Check penalties separately: a node can give its bonus while PoB ignores its drawback.

**Items**
- Flasks and charms count in PoB's numbers while `active` in `list_items` is true. Switch them with `active` of `equip_item`.
- Write rares as item text on a base from `search_items(kind="base")`. A range such as `+(20-30)%` counts as its middle. If a rolled value is a threshold, such as a number of enemies, also measure its worst roll and state both next to the headline number.
- An item on a base that PoB does not know, for example one renamed in a newer release, can vanish on load without an error. After every `load_build` check the equipment with `list_items`.
- Only equipping reports `unsupportedMods`; `load_build` and `list_items` do not. For a loaded build take the texts from `list_items(raw=true)` and equip them again.
- Equip a unique that PoB's database lacks as item text from poe2db. PoB 0.28 has no unique axes, claws or flails and only some swords and daggers; `search_items` says so in `note` when a type has none.
- A line in `unsupportedMods` may need a config option instead. Berek's rings, for example, put Cyclone on elemental ground: pass `surface` to `rotation_dps`.
- Unmet attribute requirements are only a warning. A build that has one is not finished.

**Conditions**
- A condition is a claim about the game. Switch on only what the build keeps up itself.
- An option without a source in the build does nothing: Rage needs "Gain Rage on Hit" or similar. `rotation_dps` warns about it.
- Options in seconds count whole seconds.
- The default enemy is a pinnacle boss. State the enemy for every number.
- The campaign's resistance penalty is the option `resistancePenalty`; set it for the stage.
- Spirit: look at `SpiritUnreserved`, and subtract by hand what PoB does not reserve.
- Use `custom_mods` for effects that PoB cannot read, and mark them as manual. A manual correction belongs to its source: drop it when you test the build without that support or item.

## Profiles

Define four, write them down with every option, and use the same four for all gear sets and stages. *Boss* is the headline; decisions are made in it. *Long fight* stands next to it, labelled "for long fights".

| | Boss | Long fight | Clear | Pessimistic |
|---|---|---|---|---|
| Scenario of the built-in `cyclone` profile | `boss_opening` | `boss` | `clear` | `pessimistic_boss` |
| Enemy (`enemyIsBoss`) | `Pinnacle`; `Boss` for stages before the endgame | Same | Same, to keep the numbers comparable | Same |
| Buffs that ramp up or cost a resource | Average of the first 20 s; inside a boosted window, the average of the window | Built up | What clearing sustains | Off |
| On-kill effects | Off | Off | On | Off |
| Enemy debuffs | Those the build applies itself | Same | Same | Off |
| Hits of one projectile or wave on one target | Low end of what geometry allows | Same | Middle | Low end |
| Distance to the enemy | Realistic for the skill | Same | Same | Same |

A ramp-up that restarts in every window, such as Burgeon in a channel that ends each cycle, counts with its window average in all four.

In a skill profile `"opening_s": 20` calculates the averages for Rage and Presence from the build and switches Burgeon and Momentum on. Set Rage and Presence in `config` where they are built up or off. `rotation_dps` counts the ramp-up of Burgeon and Momentum in every scenario where they are on; do not add it to `extra_more`. Average other ramps by hand.

PoB can switch most buffs only on or off. For a partial uptime use `uptime` in the scenario, or measure both states and weight them by time.

For a rotation report the peak in the window and the average over the cycle. The average is the headline.

## Baseline

Build the ladder consensus at the target level: the most common ascendancy, support gems, Spirit skills and keystones, with rares of the same quality as the planned realistic set. If the planned build has better items, you measure the gear, not the build choices. Save it as `baseline.xml` and measure all profiles.

If you loaded reference characters, run them through the same profiles. First give them the same config: allocate the campaign rewards they lack ([Campaign choices](#campaign-choices); `load_build` warns when none are allocated), and set the conditions of their own support gems, which are often missing, such as Momentum and the channelling time of Burgeon. Without that a reference looks far too weak.

Before optimising, check that the build can pay for its skill: cost per second against leech and regeneration. A build that cannot needs another tree, not a repair at the end.

## Optimisation

Log every test in `measurements.md`: what changed, boss average before and after, the factor, the cost in Life, EHP, resistances and speed, and the decision.

Search the tree after all other damage choices. Gear, runes and campaign choices change what the passives are worth, so a belt found late means another tree search.

1. **Ascendancy.** Build every plausible candidate with its own best nodes, and compare. After a switch, check the allocated IDs and jewels against that ascendancy. If a node survives the switch but a fresh allocation rejects it, check the tree's alternate versions and reload an independent build before claiming a tie. If PoB misses an effect, add an estimate and show both values. If candidates are within a few per cent, decide by measured defence and say that it is a tie.
2. **Support gems.** Get all candidates with `search_gems(compatible_with=…, type="support", limit=500)`, and test the [short list](#limits) in the weakest slot with one `compare_variants` call. Reject what needs a resource that the build does not produce.
3. **Spirit.** Compare damage per Spirit. Look for auras and banners that exclude each other.
4. **Weapon base.** Put the same mods on every sensible base. A skill with a fixed rate benefits most from damage per hit; a skill that scales with attack speed, from weapon DPS. A different weapon setup, such as two two-handed weapons with a keystone, costs passive points: give each setup its own tree before comparing.
5. **Uniques, runes, jewels.** Ladder builds often leave sockets empty. [Uniques](#uniques) has the procedure.
6. **[Campaign choices](#campaign-choices).**
7. **Anoint.** `node_power(stat="TotalDPS", type="notable", max_distance=100, sort="single", top_n=10)` ranks by the first stat set only. Measure its best five, and the notables that help only other parts (for Cyclone: Bleeding, from `search_nodes`), as an anoint with `compare_variants` in the profile.
8. **Tree.** Start from the best ladder tree for this ascendancy. Load that character and note its nodes with `get_tree(ids=true)`. Load your build again, clear its tree with `dealloc_nodes(all=true)` and allocate the noted nodes. Check the ascendancy, attribute and weapon set nodes and the jewels, then run `optimize_tree` in the boss profile with the targets for Life, maximum hit, movement speed, resistances and the recovery that pays for the skill as `floors`, and the passives the build relies on as `required`. Values that PoB inflates, such as Shock from Shocked Ground ([audit.md](audit.md)), make the search take the passives that raise them: check those first. Read the branches it returns and check the game text of every passive that gives more than 3%: one whose drawback or condition PoB ignores or the config grants goes into `forbidden`. Change the tree with `apply=true` only after that, and report the gain measured then, not the raw result of the search. Passives that change an average of `boss_opening`, such as Rage on hit, are not seen by the search: compare them with `compare_variants`. The same goes for passives that help only a part other than the first, such as Bleeding: the search never adds them and drops them first when `points` shrinks a tree. Measure them with their path, and pass the winners in `required`, also for the stages. It cannot design a tree from nothing and leaves weapon set points, jewels and ascendancy to you.
9. **Defence.** Meet the targets, and write down what each costs in damage.
10. **Utility.** Movement skill, setup skills and their supports, flasks and charms. Flasks and charms stay out of the main numbers unless the build keeps them running.

Then compare each choice with its two or three closest alternatives on the final tree, in the boss profile; [output.md](output.md#reasons) needs these numbers. Change a decision if the order changed: the best support depends on the weapon, and the best anoint on the passives you took.

Finish with a chain from the baseline to the final build: swap in the items, support gems, Spirit skills and tree one after another. The product of the factors must equal the total.

### Support order

A player whose gem has fewer support sockets than the build uses needs to know which support to socket first. Measure the order for every skill of the realistic final build, ascendancy, Spirit and triggered skills included, after the chain and before the audit, and log each step in `measurements.md`. The work counts toward the time limit for other comparisons ([Limits](#limits)).

`compare_variants` applies each variant to the full loaded build, so build every step from removals, and do not strip supports with `set_skills` ([Traps](#traps)). Pass `group` for a gem outside the main socket group.

1. **Enablers first.** A support without which the build's mechanic does not work goes first. Several of them are ordered among themselves by step 2.
2. **Add one at a time.** The step's base is a variant that removes every support not yet chosen; each candidate variant removes all of them except the candidate. Gain = candidate ÷ step base − 1. Keep the best and repeat with the rest; the last one needs no call.
3. **What to measure.** For a gem whose damage counts in the boss average, measure boss and clear in the same calls (`profile` with both `scenarios`) and order by boss; where clear picks another support at a step, name the swap for mapping. For another gem, call without `profile` and set `rank_stat` to the output the gem exists for, such as `FullDPS`, `SpiritUnreserved` or movement speed; take exact keys from `get_stats(preset="all")`. If PoB does not calculate the skill or no output moves, take the supports from the ladder (below).
4. **Recovery.** Put the outputs of the recovery balance into `stats` of each call. A support that pays for the skill goes in at the first step where the balance turns negative; run the remaining steps with it in the base.
5. **Time.** If the time limit is reached, order the remaining gems by one call that removes each support from the full set, and label those rows. It is cheaper but can rank differently, because supports interact: one that multiplies what another adds looks weak alone and strong in the full set.

**When PoB cannot measure.** For a skill PoB does not calculate, or for sockets left after the supports PoB can measure, take supports in this order:

1. **Ladder.** The supports linked to this skill in the meta sample ([how](research.md#part-a-the-meta-on-poeninja)), highest share first, down to about a tenth of the sample. Tag **(ladder)**.
2. **Gem text.** If the sample has no data for the skill, choose by the text of the skill and the support, and tag **(check in game)**.
3. **Empty.** Otherwise leave the socket empty with a reason of a few words, such as "the ladder leaves it empty (top support 2%)".

Every socket needs a measurement or one of these sources. A ladder share never replaces a measurement that PoB can make: if the ladder clearly prefers another support, keep the measured one and note the ladder's choice in one line. A support that moves no PoB output and comes from neither the ladder nor the gem text has no place in the set: replace it with the next one from step 2 of the [optimisation](#optimisation), at most once per gem, then redo its [comparison](output.md#reasons) and the chain.

[check_supports.lua](../scripts/check_supports.lua) fails on an enabled skill with fewer than five supports and no reason; prepend `local reasons = {…}` keyed by skill name, and `local sockets = <n>` for a stage whose gems have fewer sockets. Run it with [check_route.lua](../scripts/check_route.lua) before every export ([how](progression.md#check-every-tree)).

### Limits

Set a limit before every search. When it is reached, keep the best result, go on, and say in the report what was not covered.

| | Limit |
|---|---|
| Attempts at one search: runs of `optimize_tree` or a script, rounds of tree swaps, sets of items | Five at most, repeats on a later build included. Stop earlier if an attempt improves the best result by less than 1% |
| Short list per slot | The ten most popular on the ladder and the five best by a quick check: one scenario or `TotalDPS`, all candidates in one `compare_variants` call. For uniques the scan of the whole slot is the quick check |
| Full measurement in all profiles | The best three |
| Time: tree | 15 minutes |
| Time: all other comparisons together | 20 minutes |
| Time: repeats after the review | 10 minutes |

The limits apply to searches. The baseline, gear sets, stages, sensitivity and verification have no time limit, but a search inside them has the same limits. The tree of each stage or gear set is a search of its own; one run is normally enough.

Let scripts write each result to a file as it arrives, and read the file before the next decision.

## Campaign choices

Some quests give permanent bonuses, and some of them let the player choose one. [campaign-rewards.md](campaign-rewards.md) lists them for one patch, with the traps in PoB.

1. List them with `search_nodes(type="quest")`. Since PoB 0.27 they are quest nodes of the passive tree and cost no points; choices are nodes with `variantOptions`. Do not rely on remembered names; they change between PoB releases.
2. Compare PoB's list and the reference with the current patch (poe2db, patch notes). Name what PoB lacks, and find out whether a choice can be changed later.
3. A choice node gives nothing until it is allocated with an option. Measure each option on the realistic final build, then allocate the best with `alloc_nodes` in every build that has reached it. Goddess of Justice has two options of the same name: pass a line of its stats as `variant`. For levels 1–60 only say where to get it and what to take.
4. Fixed rewards are nodes without options. Allocate those that the stage has reached, and no later ones.
5. `availableAtLevel` and `remaining` count quest points by level ([campaign-rewards.md](campaign-rewards.md#traps-in-pob)), which says what to pass if the campaign is finished earlier.
6. The final build decides a choice that cannot be changed. If another variant is better early on, state what waiting costs.

## Gear sets

| Set | Rule |
|---|---|
| Starter | First weeks of a league: low to middle tiers, and only the uniques the build cannot work without |
| **Realistic** | The most damage with what players of the league really get: rares at the level of good ladder characters, not of the best few, and only available uniques |
| Ceiling | Best tiers everywhere, still legal |

Every rare has at most three prefixes and three suffixes, with mods and tiers that exist for this base and item level. `equip_item` and `list_items` warn about most violations. Write an `Item Level:` line into the text, otherwise the character level counts. Lines that PoB's mod data does not know are not checked. Name the tiers. Use the usual number of rune sockets, and mention extra sockets from corruption only as a note. Respect "Limited to: 1" on runes and jewels.

**Mod priorities.** The [gear recommendations](output.md#gear-recommendations) rank the mods of each rare by what they are worth in its set. For each gear set, make one `compare_variants` call in the boss profile, with one variant per rare slot and mod family: the item text without that line. Damage mods rank by the damage they add; the others by how far removing them moves the set below a target: the resistance cap, Life, maximum hit, Spirit or an attribute requirement. In the same call, measure the ladder's most common choice in each slot where the set has another one: a base, a unique, or, in place of a unique, a rare at the level of the set. Each call counts as an attempt in the [limits](#limits). Write the results into `measurements.md`.

**Availability decides what is the main build.** For every unique note the share of ladder characters that wear it and, if you can look it up on poe.ninja, its price, both with the date. If a build rests on an expensive or rare unique, or on an item of ceiling level, it is a variant, not the main build. State the headline also without the most expensive item.

**One main build by default.** Compare other schemes, such as one weapon against a pair, cheaply on the realistic set with the same config: one `compare_variants` call, or one `optimize_tree` run if the scheme needs other passives. Build a second scheme in full, with its own stages, tree and files, only if:
- on the realistic set it is within about 15% of the main build in the boss profile and meets the defensive targets, or
- it is the better choice for another budget or stage: clearly cheaper for similar damage, or stronger at a stage where the main build lacks its key items.

Otherwise give it one row, with its number, in the [comparison](output.md#reasons) of the choice it lost to. Build at most two schemes in full, the main build included, each with its own [time limits](#limits). If the user asks for a second scheme, build it whatever the numbers. A variant with an expensive unique, such as `final_95_uniques`, is not a second scheme.

Give the upgrade order from starter to realistic, with the gain of each step.

## Uniques

Scan all uniques that fit the slots of the build, not only the popular ones. For each slot:

1. List them with `search_items(kind="unique", item_type=…)`, with `limit` above the total. Add those missing in PoB from poe2db.
2. Measure each in place of the rare of the realistic set with `compare_variants`: the boss profile, Life, EHP and resistances.
3. Read the mods that PoB ignored (`unsupportedMods`). If one matters for the build, estimate it separately and mark it **(estimate)**.
4. Measure the best three per slot in all profiles. Measure those you recommend for earlier stages again when the [stages](#stages) are built.
5. Repair the lost stats with runes, other rares or the tree, and measure again. The repaired result is the fair comparison.

Base the verdict on the repaired number, the stages at which the item is worth it, and how many ladder characters wear it.

If a unique wins by the user's priorities, keeps the defensive targets and is [available](#gear-sets) at that stage, put it into the main set. If it wins but misses a target or is not available, deliver it as the variant `final_95_uniques` with its own row in the main table.

## Stages

The first full build is normally level 60, or the user's final level if lower. Use [campaign checkpoints](progression.md) for the path to it. These are small tests of playability and need no separate import codes unless requested.

Derive the stages from the final build, so that the player has to respec as little as possible:

1. Load the realistic final build and set the stage's level.
2. Remove the least useful end nodes until the points fit: `optimize_tree` does that and repairs the rest. Pass `points` only when the stage's real count differs from the default ([Campaign choices](#campaign-choices), item 5). It may also add passives that the final tree does not have; compare that with the respec it costs. Use only the ascendancy points available by then.
3. Use the gem levels and supports available at that level, and bases and mod tiers with an item level at or below the stage. `warnings` names items that need a higher level.
4. Set the enemy, the resistance penalty and the [campaign rewards](#campaign-choices) for the stage.
5. Repair resistances, attributes and Spirit; they break first.
6. Replace what is not available yet, and explain the substitute.
7. Measure all profiles, save, export.

If clear and boss use different links, save both configurations or give the exact swap. Measure each with its own links and identify which one supplied each headline. A support swap on the same gear and tree can share the stage layout. Check both profiles after every affected change.

Damage should rise from stage to stage, and defence should not fall without a reason. Explain a large jump: it usually comes from one item. Check a dip: it comes from a mistake or from a stronger enemy in the profile.
