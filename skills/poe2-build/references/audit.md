# Audit and verification

Try to prove the result wrong. Fix what you find, measure again, and write the factor of each correction into `measurements.md`. Most corrections lower the number; that is the purpose.

## Checklist

**Counted twice, or spent and kept**
- [ ] Does a support or skill consume a resource (Rage, charges, Glory, Life) that the configuration also counts as full? Compare gain and spending per second.
- [ ] Is an effect that PoB already applies also entered by hand (config, `custom_mods`, `extra_more`)?
- [ ] Does a part of the rotation contain damage that another stat set already has?
- [ ] Ailments that do not stack: only the strongest counts. Is the number of applications real?

**Impossible at the same time**
- [ ] Auras, banners, stances, heralds or marks that cannot be active together. In particular, only one banner can be placed at a time.
- [ ] Skills that need different weapons: each group is bound to a weapon set with the right weapon, and the buffs survive the swap.
- [ ] One movement or channel at a time; the time of every setup action is in the cycle.

**Uptime**
- [ ] Every buff, debuff, ground effect and charge: where it comes from, how long it takes to build up, how long it lasts, also on a boss without adds.
- [ ] Effects that ramp up count at their average over the fight, not their maximum.
- [ ] Shock, Freeze, stun, Armour Break and similar on bosses: confirmed, or an assumption with sensitivity?
- [ ] Flasks and charms count only as a bonus.

**Geometry**
- [ ] Hits per target, distance-dependent supports, overlapping areas: conservative on a boss.
- [ ] If a support reduces the area, PoB's DPS shows only the gain. State how much area is lost.

**Items and character**
- [ ] The weapon of the realistic set is not better than the best on the ladder.
- [ ] Mods, tiers, bases and sockets are legal; limits of one per character are respected.
- [ ] Attributes, Spirit, passive, ascendancy and weapon set points are within budget.
- [ ] Every item line and every important passive has an effect in PoB, or is listed as manual.

**Survival**
- [ ] Balance over a whole cycle: leech + regeneration − cost of the skill − cost of the setup. State the share of the leech that can be lost before the balance turns negative; monsters can resist leech, and PoB does not model that.
- [ ] Resistances are capped without flasks and charms.
- [ ] The rotation recovers after the player is stunned or the boss is invulnerable for a phase.

**Comparison**
- [ ] The baseline has items of the same quality and runs through the same profiles.
- [ ] The product of the chain's factors equals the total.
- [ ] Old and new numbers come from the same PoB version, data patch and profile.

**Sources**
- [ ] No PoE1 numbers. Contradictions between poe2db, patch notes and PoB are stated.

## Sensitivity

Measure the boss average at the realistic low and high end of each manual assumption, and sort by effect. If an assumption changes the boss average by more than about 10%, state it next to the headline number and add it to the in-game checks.

## Review

One round, after the audit and before the verification. Give the build folder to a subagent that did not work on the build, without your conclusions. Without subagents, do it yourself as a separate pass that starts from the files, not from memory. The reviewer checks:

- the profiles are the same for all builds and stages, and for the baseline;
- every accepted decision has a measurement in `measurements.md` that supports it;
- the checklist above, with fresh eyes;
- the headline numbers and the two or three largest gains, by running them in their own `pob-cli` process.

Fix confirmed findings once and measure again. Write the result into `measurements.md`: found, fixed, rejected and why. It does not go on the build page.

## Verification

1. **Round trip.** For each build call `save_build`, load the file with `load_build(xml_path=…)` and compare the numbers. Load the text of every `.pob.txt` with `load_build(pob_code=…)` and compare again. Check that all items are still equipped.
2. **Fresh process.** Write `control.json`, a list of calls for `pob-cli run`:

   ```json
   [
     {"tool": "engine_info", "args": {}},
     {"id": "final_95", "tool": "load_build", "args": {"xml_path": "final_95.xml"}},
     {"id": "final_95 boss", "tool": "rotation_dps", "args": {"profile": {"name": "my-skill"}, "scenario": "boss"}},
     {"id": "final_95 stats", "tool": "get_stats", "args": {"preset": "core,defence"}}
   ]
   ```

   Replace the `profile` object with the full contents of `profile.json`. For a skill without a profile use `set_config` and `get_stats` instead of `rotation_dps`. Cover all builds and profiles. Run it from the build folder with the command in SKILL.md, and compare each number with the tables. Keep the script with the build, so that the calculation can be repeated after the next patch.
3. **Tables.** Fill them from the verification output, not from notes made along the way.
