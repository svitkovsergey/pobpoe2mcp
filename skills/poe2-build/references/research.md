# Research: meta, patches, PoB version

Output: `research.md` in the build folder. Mark where each statement comes from: official (GGG), datamined (poe2db), ladder (poe.ninja), guide, or player report. Write "not confirmed" instead of guessing.

## Is this source about Path of Exile 2?

| Use | Address | Check in the content |
|---|---|---|
| Ladder | `https://poe.ninja/poe2/builds` | The path has `/poe2/`; league and classes belong to PoE2 |
| Game data | `https://poe2db.tw/us/<Name>` | The host is `poe2db.tw`; `poedb.tw` is PoE1 |
| Patch notes | `https://pathofexile2.com/community/patch-notes` | The title names Path of Exile 2 or a PoE2 version |
| PoB | `https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/releases` | The repository name ends in `-PoE2` |
| Guides | Any site | The page says PoE2 and the patch. Otherwise drop it |

Signs of PoE1: versions 3.x, coloured or linked gear sockets, "Awakened" supports, utility flasks, a class or ascendancy that is not in `classes` of `engine_info`.

poe.ninja and the patch notes page are drawn by JavaScript. An empty or title-only fetch result does not mean that there is no data; open the page in a browser tool. If a site refuses automated reading, use another source and do not work around the block.

Fallbacks: for patch notes the PoE2 forum on `https://www.pathofexile.com/forum/view-forum/2212`; for the ladder, ask the user for the filtered page or for import codes of good characters. If the ladder stays unreadable, use guides as the consensus and say in the summary that the meta is not verified.

## Part A: the meta on poe.ninja

1. Open the builds page, pick the league, and filter by class (all its ascendancies) and then by the skill. The filters end up in the URL (`?class=…&skills=…`); keep the URLs for the report.
2. Record the snapshot date, the sample size, and the highest levels reached. With fewer than about a hundred characters for the filter, say that the sample is thin and widen it: another league of the same patch, or the skill across classes.
3. Collect:
   - share of the skill in the class, and the split by ascendancy;
   - support gems of the skill with their shares; Spirit skills; weapon types; keystones; ascendancy notables; uniques with their shares;
   - median Life or Energy Shield, EHP, resistances and movement speed of the top characters, and the best values in the sample;
   - the best weapon that someone actually wears. It limits what "realistic" may mean later.
4. Open three to seven characters, including the best by level and by EHP. Note support gems, items with mods, tree, ascendancy and weak spots. Keep the URLs as references. The character page offers a PoB import code; load one or two with `load_build(pob_code=…)`.
5. Read two or three current guides for the reasons behind the choices: rotation, mechanics, known problems.
6. List what the popular builds do badly: uncapped resistances, low Life, unused Spirit, empty anoint or jewel sockets, supports of a lower tier, conflicting scaling. These are the cheapest improvements.

Read ladder numbers carefully:

- A "main skill" on poe.ninja is any skill with enough supports. Shares therefore add up to more than 100% and include secondary copies.
- Its DPS is also a PoB number, with the same blind spots. A missing DPS usually means that PoB cannot add the skill up.
- Popularity shows what is available and playable, not what is best.

If the skill is hardly played, there is no consensus to copy. Take the closest archetype (same weapon, damage type and defence) as the baseline and say so.

## Part B: patches and PoB

1. Find the newest PoE2 version and hotfix, and read everything from the last major patch on. Extract changes to the skill, its supports, the class, the ascendancies, the weapon type, and the defensive or ailment rules that the build relies on.
2. Take the current numbers of the skill from poe2db: damage per gem level, rates, durations, limits, requirements, hidden stats.
3. Note the PoB release in use. It must be the latest one; SKILL.md, section 2, has the check and the switch.
4. Check whether PoB knows the skill:
   - `search_gems` finds the gem and its supports;
   - its numbers match poe2db at two or three gem levels;
   - `get_stats` gives a plausible DPS, and changing one modifier changes it by the expected amount;
   - `dataPatch` of `engine_info` shows which gaps of PoB the server fills in memory. The PoB app does not have these fixes, so the user will see other numbers there.
5. List the skill's known bugs from the official forum, marked as player reports, and do not build around them.

If the game and PoB disagree, say which number is used and why.

## Review

One round, before any calculation. Give `research.md` and the source links to a subagent that did not collect the data. Without subagents, do it yourself as a separate pass that starts from the sources, not from your notes. The reviewer opens the pages again and checks:

- every source is about PoE2, the right league and the right patch; the snapshot date is stated;
- sample size, shares and medians that the build relies on;
- support gems and items of at least two reference characters;
- the latest game patch and the PoB version.

Correct what is wrong. Remove what cannot be confirmed, or mark it "not confirmed" and keep it out of the calculation. Add the result to the sources in `research.md`: what was checked, what was wrong, what was dropped. A live ladder moves; small differences from a later snapshot are not errors.

## Handover to the calculation

End the file with:

- the consensus build: class, ascendancy, support gems, Spirit, weapon, uniques;
- defensive targets;
- weaknesses to fix;
- contradictions to settle in PoB;
- sources with game, patch and date.

Set the targets above the ladder's median and below its best. Capped elemental resistances come first, then Life or Energy Shield, EHP, maximum physical hit, Chaos Resistance, movement speed, and recovery that covers the costs of the skills.
