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
- [ ] Attributes, Spirit, passive, ascendancy and weapon set points are within budget.
- [ ] Campaign rewards are set explicitly: every choice is made, and no stage has a reward from later.
- [ ] Every item line and every important passive has an effect in PoB, or is listed as manual. This includes penalties.

**Survival**
- [ ] Balance over a whole cycle: leech + regeneration − cost of the skill − cost of the setup. State the share of the leech that can be lost before the balance turns negative; PoB already applies the leech resistance of monsters by level.
- [ ] Resistances are capped without flasks and charms.
- [ ] The rotation recovers after the player is stunned or the boss is invulnerable for a phase.

**Comparison**
- [ ] The baseline has items of the same quality and runs through the same profiles.
- [ ] The product of the chain's factors equals the total.
- [ ] Old and new numbers come from the same PoB version, data patch and profile.
- [ ] Every skill gem of the final build has its [support order](calculation.md#support-order).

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

   Replace the `profile` object with the full contents of `profile.json`. Cover all builds and profiles. Run it from the build folder with the command in SKILL.md, and compare each number with the tables. Keep the script with the build, so that the calculation can be repeated after the next patch.
3. **Tables.** Fill the tables of the delivered builds from the verification output, not from notes made along the way.
