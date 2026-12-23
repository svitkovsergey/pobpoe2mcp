# Rotation DPS

PoB computes the hits of a skill, one stat set at a time. It does not combine them into a rotation: for Cyclone it knows the hit of a blood wave but not how many waves hit. `rotation_dps` adds that, using a skill profile. The skill must be in the main socket group.

## Result

| Value | Meaning |
|---|---|
| `parts` | DPS of each part, with hit, rate and source |
| `peakWindowDps` | Sum of the parts during the boosted window |
| `rotationAverageDps` | Damage of one cycle / cycle length |

One cycle is the setup, the boosted window and, if `cycle_s` is longer, a plain phase. Damage over time keeps counting after the window for its duration, at most until the next window.

`rotation_dps` measures `setup_s` and `setup_dps` from one use of each setup skill if all of them are in the build; otherwise it uses `fallback_s` without damage. The measurement uses the config of the scenario, so the setup differs between scenarios.

`surface` puts the skill on one of the profile's surfaces, `none` takes it off; without `surface` the build's own config stays. `surface_chance` below 100 is the share of the time on the surface: both states are measured and weighted, like `uptime`.

`extra_more` adds multipliers PoB cannot calculate: `[{"name": "…", "more_pct": 15, "applies_to": ["wave"]}]`. Without `applies_to` it affects every part. `parts` overrides part fields, for example `{"disk": {"hits": 2}}`. `config` overrides config options for this call. `uptime` gives the share of the time an on/off option is on, for example `{"bannerPlanted": 0.75}`: both states are measured and weighted. Several options count as independent, and each one doubles the time. `dps` is then the average; `perHit` and the other details describe the state with the options on.

`cyclone_dps` is a shortcut with its own names: `stance` and `ground` for `modes` and `surface`, `breakdown` for `parts`. Its setup is 1.5 s without damage unless you pass one.

## Profiles

`profile` is `"cyclone"` or an object with these fields. [cyclone.json](../src/pob_mcp/profiles/cyclone.json) is a complete example.

| Field | Meaning |
|---|---|
| `skill_id` | PoB skill id (`skillId` in `search_gems`) |
| `window_s` | Length of the boosted window; without it, pass `window_s` or `cycle_s` in the call |
| `setup` | `skills` used before the window, `fallback_s` if they are not in the build |
| `parts` | List of damage parts, see below |
| `surfaces` | Surface name → config values that put the skill on it, e.g. `{"shocked": {"cycloneElement": "Lightning"}}` |
| `scenarios` | Named presets: `config`, `parts`, `uptime`, `extra_more`, `surface`, `opening_s`, `overhead` |

| Part field | Meaning |
|---|---|
| `name` | Name used in results and overrides |
| `stat_set` | Number of the stat set, from 1 |
| `output` | PoB output value, such as `TotalDPS` or `AverageDamage` |
| `interval_s`, `per_emission` | Seconds between emissions and their number; turns a hit into DPS |
| `hits` | Hits per emission on one target |
| `max_hits` | `{"duration_output": …, "every_s": …}`: limits `hits` to that PoB output / `every_s`, rounded down |
| `rate_scales_with_speed` | Multiply the rate by the attack or cast speed modifiers of the build |
| `mode` | Part is active only if `modes` in the call contains this name; without `modes` every part is active |
| `outside_window` | Part also deals damage in the plain phase |
| `tail_output` | PoB output with the duration of the damage over time |
| `applications` | `{"from": part, "config": option}`: the number of active ailments that the earlier part `from` applies goes to the config option. Only for parts that always inflict the ailment; needs `tail_output` |

`opening_s` averages what builds up over the first seconds of a fight and switches Burgeon and Momentum on if the build has them. The values come from the build; `assumptions.opening` shows them. An option that `config` or `uptime` sets keeps that value:

| Effect | Average |
|---|---|
| Rage | Grows from 0 to the build's maximum. The rate is the sum of its "Gain N Rage on Hit" lines and the Rage supports of the main skill, each at most once per use of the skill and once per 0.5 s (assumption). Other sources count as 0. Bonuses "while not at maximum Rage" stay on for the whole average |
| Enemy in your Presence (Attrition) | Half of `opening_s` |

Burgeon and Momentum restart in every window, so their ramp-up counts in every call, with or without `opening_s`; `assumptions.extraMore` shows it:

| Support | Average of the window | Counts if |
|---|---|---|
| Burgeon | Grows with every full second, starting from 0 | `multiplierChannelling` reaches the cap of the support; a lower value stays as your own average |
| Momentum | Off for the first 2 m, at the build's movement speed during the skill | `momentumDamage` is on and has no `uptime` |

Both stay ramped up in the plain phase. Remove ramp-ups entered by hand in `extra_more`: a negative entry with the support in its name, such as `Burgeon II ramp-up`, replaces the calculated one on its parts, with a warning; under any other name it counts twice.

`overhead` lists time without damage in every cycle: `{"name": …, "seconds": x}`, or `use_times` instead of `seconds` for multiples of one use of the skill. With `skill` it counts only if the build has that skill. It is ignored if the call passes `setup_s`.

`window_s`, `interval_s`, `per_emission`, `hits` and `every_s` are numbers or `{"stat": "<PoB stat id>", "scale": x}`, read from the constant stats of the part's stat set (`window_s`: stat set 1).

`search_gems(query, detail=true)` lists the stat sets of a skill and their constant stats in `statSets`.

## Cyclone

| Part | Formula |
|---|---|
| `spin` | `TotalDPS` of the Cyclone stat set |
| `wave` | `AverageDamage` of Blood-Enhanced / 0.62 s × attack speed modifiers |
| `disk` | `AverageDamage` of Sand-Enhanced / 0.333 s × hits per disk |
| `bleed` | `BleedDPS` of Blood-Enhanced with the applications of the waves |

PoB 0.27 rates the wave and disk stat sets itself: their `TotalDPS` assumes one wave per 0.62 s and every disk hitting 8 times. The profile reads only their hit (`AverageDamage`) and applies its own rates, so nothing is counted twice.

Elemental ground is native since PoB 0.27 (`cycloneElement`, chosen by `surface`). PoB applies it to the spin only, as the game's skill text does; waves and disks gain nothing from it.

Only the strongest Bleeding deals damage. PoB estimates it from the attack rate of the spin, but only waves inflict Bleeding, so the profile passes the number of waves.

The waves keep the enemy Bleeding all cycle, so `boss_opening`, `boss` and `clear` set `conditionEnemyBleeding`. With `modes: ["sand"]` pass `config: {"conditionEnemyBleeding": false}`.

These defaults are assumptions, not game data: 1 hit per wave, 3 hits per disk, and attack speed scaling the wave rate but not the disk rate. A disk can hit at most once per 0.15 s of its duration, 8 times without duration modifiers.

### Scenarios

Compare builds only under the same scenario.

`boss_opening` is the average of the first 20 s and the number to judge a build by. `boss` is a long fight with Rage and Presence built up. In all scenarios Burgeon and Momentum restart in each window, and every cycle has the end of the channel.

| | `boss_opening` | `boss` | `clear` | `pessimistic_boss` | `pessimistic_clear` |
|---|---|---|---|---|---|
| Hits per disk | 2 | 2 | 3 | 2 | 3 |
| Rage | average of 20 s | 30 | 44 or the build's maximum | 0 | 0 |
| War Banner | 75% uptime | 75% uptime | always | no | no |
| Enemy in your Presence (Attrition) | 10 s | 20 s | 0 s | 0 s | 0 s |
| Burgeon and Momentum | average of the window | average of the window | average of the window | average of the window | average of the window |
| End of the channel | yes | yes | yes | yes | yes |
| Placing the banner | yes | yes | yes | no | no |
| Killed recently | no | no | yes | no | yes |
| Onslaught | no | no | as in the build | no | as in the build |
| Enemy Shocked | as in the build | as in the build | as in the build | no | no |
| Elemental ground | as in the build | as in the build | as in the build | none | none |

All use an enemy distance of 1.5 m and leave the enemy type to the build. `boss_opening` and `boss` measure the build with and without the planted banner and weight both; since PoB 0.27 the banner also grants attack speed, so the end of the channel is also measured with and without it. Placing the banner costs 0.25 s per cycle: one use of 0.5 s every second cycle. An option without a source in the build, such as Rage, has no effect; `warnings` says so. It also names debuffs such as Intimidate or Maim that the config switches on although nothing in the build mentions them. It cannot judge Shock and other ailments, your own conditions, or how long a debuff lasts.

What separates `boss_opening` from `boss`, one step after another, on the [example build](../skills/poe2-build/references/example-cyclone-duelist.md):

| Step | Average | Factor |
|---|---|---|
| `boss` | 752,853 | |
| Rage 24.4 instead of 30: two jewels give 4 per second | 722,015 | −4.1% |
| Enemy 10 s in Presence instead of 20 s (Attrition) | 688,145 | −4.7% |
| `boss_opening` | **688,145** | **−8.6%** |

Berek's Grip, Pass and Respite put Cyclone on elemental ground. PoB does not read that line, so pass `surface`.

### Example

[examples/cyclone_l90.json](../examples/cyclone_l90.json) builds a level 90 Duelist with a rare Greatsword. Against a Pinnacle boss it gives:

| `cyclone_dps` call | Spin | Wave | Disk | Bleeding | Peak | Average |
|---|---|---|---|---|---|---|
| Defaults | 7,367 | 15,585 | 6,880 | 4,526 | 34,359 | 28,392 |
| Chilled ground | 9,546 | 15,585 | 6,880 | 4,526 | 36,537 | 30,135 |
| Blood stance only, 10 s cycle, 2 s setup, `extra_more` 15% | 8,473 | 17,923 | | 4,812 | 31,207 | 22,546 |

## Data patch

`data_patch.lua` fills gaps of PoB 0.27.0 in memory. Each step first checks PoB's own data and is skipped if the gap is closed; `engine_info.dataPatch` lists the result.

| Gap | Fix |
|---|---|
| Skills that hit with both weapons count one hand | Stat map |
| Haemorrhage's explosion and Perforate's drill hit with both weapons when dual wielding, although the game text gives them only less damage | Stat map without the double hit |
| Herald of Blood does not increase the Magnitude of Bleeding | Stat map |
| Pure Brutality lost its 30% more Physical Damage in PoB 0.27 | Stat map |
| Stoicism is capped at 20% | Cap raised to 30% |
| Old trees (0_1, 0_2) link 38068 directly to 56409, a line drawn across Stormbreaker; the game has no such link | The tree data is checked on load: a link drawn across nodes that connect its ends by themselves is removed, any other link drawn across a node is kept and warned about |

PoB 0.27 has native base flags for attack skills and native elemental ground for Cyclone, so those steps are gone. Its tree 1_0 comes from the game data, without the false link 37084-58815.

The PoB GUI works without the patch and shows lower damage for such builds. The GUI also keeps the false links of the old trees; the tools warn when a loaded build relied on one ([below](#passive-tree-warnings)).

## Campaign rewards

Since PoB 0.27 the permanent campaign rewards are quest nodes of tree 1_0: `search_nodes(type="quest")` lists them, and `alloc_nodes` allocates them for no points. Options are chosen like other choice nodes; Goddess of Justice has two options of the same name, so pass a line of its stats as `variant`. The configuration options of older releases do nothing now: `load_build` warns when a build still holds them or has no quest node.

## Passive tree warnings

When PoB loads a build, it silently drops allocated nodes that are not connected to the class start. `load_build` names them and the unallocated nodes that would reconnect them; `get_tree`, `save_build`, `export_code` and the other tools repeat the warning until the tree changes. The tools also name a link that a build needs and that is drawn across an unallocated node.

## What to trust

Hits, speed, defences and everything from tree, gear and supports are regular PoB results. Results that depend on hits per target, rotation timing or `extra_more` are for comparing variants, not absolute numbers.

PoB 0.27.0 does not calculate these effects; account for them with `extra_more`:

- Overchannel, Medved's Felling, Bloodthirst, Wind Blades, Vampirism and the damage of Open Wound II.
- Ancestral Call II on channelled skills.

Also not modelled: Parried, stances, Frenzy Charges from Engage, Blood Loss, the second strike of Bloodied Blade and Eviscerate hitting with both weapons when dual wielding (PoB alternates the hands). Expanse gives Cyclone a cooldown in PoB, which makes its DPS meaningless.
