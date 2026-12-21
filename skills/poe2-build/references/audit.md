# Audit and verification

Try to prove the result wrong. Fix what you find, measure again, and write the factor of each correction into `measurements.md`. Most corrections lower the number; that is the purpose.

## Checklist

**Counted twice, or spent and kept**
- [ ] For a stored resource, separate generation from damage. Bound the boosted time by the starting stock, generation, cap and consumption during the actual channel windows. Show sustained and resource-rich rates separately. Include only damage that fits the rotation.
- [ ] Does a support or skill consume a resource (Rage, charges, Glory, Life) that the configuration also counts as full? Compare gain and spending per second.
- [ ] Is an effect that PoB already applies also entered by hand (config, `custom_mods`, `extra_more`)?
- [ ] Does a part of the rotation contain damage that another stat set already has?
- [ ] Ailments that do not stack: only the strongest counts. Is the number of applications real?

**Impossible at the same time**
- [ ] Check the actual skill output after applying a support. If PoB accepts a totem support but the limit stays unchanged, compare the game text and stat mapping. Keep unconfirmed extra hits out of the total. Count placements, projectiles and hits separately.
- [ ] Auras, banners, stances, heralds or marks that cannot be active together, by the rules of the current patch (in 1.0.0: one banner of each type).
- [ ] Skills that need different weapons: each group is bound to a weapon set with the right weapon, and the buffs survive the swap.
- [ ] One movement or channel at a time; the time of every setup action is in the cycle, including the end of a channel and placing banners or totems.

**Uptime**
- [ ] Every buff, debuff, ground effect and charge: where it comes from, how long it takes to build up, how long it lasts, also on a boss without adds.
- [ ] Every condition switched on in the config has a source in the build. `warnings` finds only debuffs that nothing mentions; check Shock, other ailments and your own conditions yourself.
- [ ] Shock from Shocked Ground: PoB raises it with Magnitude of Ailments, but only its base of 20% is confirmed ([poe2db](https://poe2db.tw/us/Shock)). If `CurrentShock` in `get_stats` is higher and no confirmed source explains it, correct it with `extra_more`: `more_pct` = (120 ÷ (100 + `CurrentShock`) − 1) × 100, only in scenarios with Shock. `conditionShockEffect` cannot lower it.
- [ ] Effects that ramp up count at their average over the fight, not their maximum.
- [ ] Shock, Freeze, stun, Armour Break and similar on bosses: confirmed, or an assumption with sensitivity?
- [ ] Flasks and charms count only as a bonus.

**Geometry**
- [ ] Hits per target, distance-dependent supports, overlapping areas: conservative on a boss.
- [ ] If a support reduces the area, PoB's DPS shows only the gain. State how much area is lost.

**Items and character**
- [ ] At each [campaign checkpoint](progression.md), the next passive is reachable, the links work together and the first cast and repeat cycle are affordable. Count refunds and verify any bridge before removing the old path.
- [ ] The weapon of the realistic set is at the level of good ladder characters, not of the best few: count how many of the sampled characters have one as good.
- [ ] The headline does not depend on an item that nobody on the ladder wears. The result without the most expensive item is measured.
- [ ] Mods, tiers, bases and sockets are legal for this slot, item level and character level; limits of one per character are respected.
- [ ] [Gear recommendations](output.md#gear-recommendations): every base, unique and mod family exists in the current game data (`search_items`, poe2db) and can roll on that base at that item level; each value lies within the range of its tier and matches the item in that set's `.xml`; the order follows the [mod priorities](calculation.md#gear-sets) in `measurements.md`; every ladder share and count is in `research.md` with its date.
- [ ] Attributes, Spirit, passive, ascendancy and weapon set points are within budget.
- [ ] Campaign rewards are set explicitly: every choice is made, and no stage has a reward from later.
- [ ] Every item line and every important passive has an effect in PoB, or is listed as manual. This includes penalties.

**Leveling**
- [ ] Every gem, support and unique of the [Leveling section](leveling-section.md) is usable from the first level of its row, or from the level written next to it; the support order and each "Why" come from `measurements.md`; each unique has a looked-up price within the cap, with league and date. Drop a row that fails.

**Survival**
- [ ] Balance over a whole cycle: leech + regeneration − cost of the skill − cost of the setup. State the share of the leech that can be lost before the balance turns negative; PoB already applies the leech resistance of monsters by level.
- [ ] Resistances are capped without flasks and charms.
- [ ] The rotation recovers after the player is stunned or the boss is invulnerable for a phase.

**Comparison**
- [ ] The baseline has items of the same quality and runs through the same profiles.
- [ ] The product of the chain's factors equals the total.
- [ ] Old and new numbers come from the same PoB version, data patch and profile.
- [ ] Every skill of the final build, ascendancy, Spirit and triggered skills included, has its [support order](calculation.md#support-order) or a reason for each empty socket.

**Sources**
- [ ] No PoE1 numbers. Contradictions between poe2db, patch notes and PoB are stated.

## Sensitivity

Measure the boss average at the realistic low and high end of each manual assumption, and sort by effect. If an assumption changes the boss average by more than about 10%, state it next to the headline number and add it to the in-game checks.

## Review

One round, after the audit and before the verification. The reviewer gets the build folder and checks:

- the profiles are the same for all builds and stages, and for the baseline;
- every accepted decision has a measurement in `measurements.md` that supports it;
- the checklist above, with fresh eyes;
- the headline numbers and the two or three largest gains, by running them in their own `pob-cli` process.

Fix confirmed findings once and measure again. Write the result into `measurements.md`: found, fixed, rejected and why. It does not go on the build page.

## Verification

1. **Round trip.** For each build call `save_build`, load the file with `load_build(xml_path=…)` and compare the numbers. Load the text of every `.pob.txt` with `load_build(pob_code=…)` and compare again. Check equipped items, allocated IDs, ascendancy, attribute choices, enabled groups, main stat set and weapon bindings. Switch sets and check Spirit, requirements and lost defences. Restore the intended active set before measuring.
2. **Fresh process.** Write `control.json`, a list of calls for `pob-cli run`:

   ```json
   [
     {"tool": "engine_info", "args": {}},
     {"id": "final_95", "tool": "load_build", "args": {"xml_path": "final_95.xml"}},
     {"id": "final_95 boss", "tool": "rotation_dps", "args": {"profile": {"name": "my-skill"}, "scenario": "boss_opening"}},
     {"id": "final_95 long fight", "tool": "rotation_dps", "args": {"profile": {"name": "my-skill"}, "scenario": "boss"}},
     {"id": "final_95 stats", "tool": "get_stats", "args": {"preset": "core,defence"}}
   ]
   ```

   Replace the `profile` object with the full contents of `profile.json`. Cover all builds and profiles, and add the two checks of every export ([how](progression.md#check-every-tree)). Run it from the build folder with the command in SKILL.md, and compare each number with the tables. Keep the script with the build, so that the calculation can be repeated after the next patch.
3. **Tables.** Fill the tables of the delivered builds from the verification output, not from notes made along the way.

## Verified claims

The build states only what meta or math supports. Players act on every line, and a guess in careful words reads as advice. A worker who did not write the deliverables runs this gate after the page is built and before the [Last check](output.md#last-check), on the page, the final message and every delivered `.md` file except `research.md` and `measurements.md`, which are the basis and keep their source labels.

| Basis | Supports | Required record | Kept in |
|---|---|---|---|
| Meta | What players use and wear, and prices: shares, medians, the best item seen. A share may be the why of a choice that adds no damage or that PoB cannot measure, worded as usage ("on 41% of the sample"), never as strength; a ladder order of supports is an order of usage | poe.ninja PoE2 or the user's imported characters: filter, sample size, share or count, and date; for prices: league, value, date | `research.md` |
| Math | Damage, defence, recovery, and every "better", "worse" or "needed" | A PoB measurement through the `pob` tools: what was compared, in which profile, the result; or a formula on PoB values | `measurements.md`, `control_out.json` |

A statement of what a gem, item, passive or rule does is verified if it comes from PoB's data, poe2db or the patch notes of the current patch, with the source in `research.md`; where they disagree, the [ranking in research.md](research.md#part-b-patches-and-pob) decides. Popularity is not proof of strength, and a guide, a player report or memory is no basis: at most a lead to test. Playstyle is stated only as mechanics or numbers: setup seconds, channel, cost per second.

1. List the claims: every recommendation, comparison, reason, number, item, gem or passive suggestion, and every statement about playstyle or mechanics.
2. Find the row in `measurements.md` or `control_out.json`, or the source in `research.md`, that backs each claim. Check the files, not what a worker reported about them.
3. Send all unbacked claims worth keeping to the calculation worker in one batch, within the time for repeats in the [limits](calculation.md#limits). Delete what is not backed by then. A new number for a delivered build goes into `control.json`, and the verification runs again. Softer wording is not a third option: a sentence that rates or recommends without a row or source goes, whatever its words (probably, may, seems, worth trying, reportedly) and in any language.
4. A claim that rests on a limit stays, with one tag in bold parentheses like **(estimate)** right after the claim:

   | Tag | Claim rests on |
   |---|---|
   | **(estimate)** | A formula for what PoB does not parse, shown in the files |
   | **(assumption)** | A manual value, with its measured sensitivity |
   | **(not calculated)** | An effect PoB does not calculate |
   | **(ladder)** | A support PoB cannot measure, chosen by its share in the meta sample ([Support order](calculation.md#support-order)) |
   | **(thin sample)** | Meta from under about a hundred characters ([research.md](research.md#part-a-the-meta-on-poeninja)) |
   | **(not verified)** | Meta or patch that could not be read ([SKILL.md](../SKILL.md#3-research)); in `research.md` this is "not confirmed" |
   | **(check in game)** | What only the game can settle, with what each answer would change; this includes a bug known only from forum reports and a support chosen from the gem text |

   Every such claim carries its tag, and no tag stands in for a check that the limits still allowed.

The page carries the decisions and the comparisons of [Reasons](output.md#reasons), and cites nothing outside its Sources section; the basis stays in the files above. Name what the gate deleted in the final message, one line each, not on the page.
