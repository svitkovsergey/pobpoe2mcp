# Research: meta, patches, PoB version

Output: `research.md` in the build folder. Mark where each statement comes from: official (GGG), datamined (poe2db), ladder (poe.ninja), guide, or player report. Write "not confirmed" instead of guessing.

## Is this source about Path of Exile 2?

| Use | Address | Check in the content |
|---|---|---|
| Ladder | `https://poe.ninja/poe2/builds` | The path has `/poe2/`; league and classes belong to PoE2 |
| Game data | `https://poe2db.tw/us/<Name>` | The host is `poe2db.tw`; `poedb.tw` is PoE1. In names a space is `_` and apostrophes are dropped |
| Patch notes | `https://pathofexile2.com/community/patch-notes`; each one is at `/community/post/<id>` | The title names Path of Exile 2 or a PoE2 version |
| PoB | `https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/releases` | The repository name ends in `-PoE2` |
| Unique prices | `https://poe.ninja/poe2/economy/<league>/<category>`, such as `unique-armours`, `unique-weapons`, `unique-accessories` | The path has `/poe2/` and the league is the build's. Show values in Exalted Orbs (toolbar); the table also gives the required level and the number of listings |
| Guides | Any site | The page says PoE2 and the patch. Otherwise drop it |

Signs of PoE1: versions 3.x, coloured or linked gear sockets, "Awakened" supports, utility flasks, a class or ascendancy that is not in `classes` of `engine_info`.

poe.ninja and the patch notes page are drawn by JavaScript. An empty or title-only fetch result does not mean that there is no data; open the page in a browser tool. Major patch notes are long and partly collapsed: expand everything, save the text to a file and search it. If a site refuses automated reading, for example with a challenge page such as "Just a moment...", use another source. A browser tool that loads the page normally is not a workaround.

If the ladder cannot be read, invite the user to share a saved selection or imports and take patch-matched guides as candidates to measure, not as evidence. Tag missing shares, medians, prices and real weapon examples **(not verified)**. Use provisional defensive targets and state how you chose them.

## Comparing a supplied guide

Read the visible instructions and any embedded character, tree and stage data. For a saved HTML file, inspect the text and JSON without running its scripts. Verify what an export encodes before loading it. A trade search, tree link and complete PoB build answer different questions.

- Separate the author's recommended alternatives from the equipped example. Check the actual weapon set, ascendancy, curse limit, attributes and Spirit at the stated level. Label the author's displayed stats as such.
- To isolate a link change, swap the **whole** differing group on the same character and profile. Measure conditional supports with the condition on and off, and check whether the preceding casts leave it active.
- Compare full rotations only when the sources, timings and costs are known for both. Otherwise name the component measured and the contributions still missing. A hybrid that adds another skill or curse needs its own resource and equipment checks.

## Part A: the meta on poe.ninja

1. Open the builds page, pick the league, and filter by class and then by the skill. The class alone means characters without an ascendancy, so select its ascendancies too (names in `classes` of `engine_info`): `?class=Master+at+Arms%2CKnight%2CDuelist&skills=…`. Keep the URLs for the report.
2. Record the date you read the page, the snapshot label ("Day N"), the sample size, and the highest levels reached. In a young league also look at high levels only (`&min-level=88`): shares can change a lot. With fewer than about a hundred characters for the filter, say that the sample is thin and widen it: another league of the same patch, or the skill across classes.
3. Collect:
   - share of the skill in the class, and the split by ascendancy;
   - support gems of the skill with their shares, and those of every other skill the build may use, Spirit and ascendancy skills included: add the skill to the filter (`&skills=Cyclone%2CBlood+of+the+Arena`) and read the panel `<SKILL> LINKED GEMS` in the sidebar. Keep the class, ascendancy, main skill and level filter of the sample. Shares are of the filtered sample; a skill that the site lists under Main skills also narrows the sample, so note its count. Record the date;
   - setup and movement skills; Spirit skills; weapon types; keystones; ascendancy notables; anoints; jewels; uniques with their shares;
   - median Life or Energy Shield, EHP, resistances and movement speed of the top 100 by level, and the best values in the sample. Resistances, speed and maximum hit are hidden until you switch them on under Columns;
   - the best weapon that someone actually wears; open 10 to 15 characters from the top by DPS. It limits what "realistic" may mean later;
   - gear by slot, for the [gear recommendations](output.md#gear-recommendations). In the `ITEMS` panel pick each slot in turn and record its uniques with their shares and the share of rares, such as "Rare Helmet 19%". The panel names rares by item class only and has no mod statistics. For each rare slot, filter on the rare (`&items=Rare+Helmet`) and open up to five characters from the top by level. In a browser tool, hovering the item shows its base, item level and mods; "Copy Path of Building item code" gives the same as text. Record each base with its count, and the mod families that most of those rares carry. Record the sample, the counts and the date, and call a count under three thin.

   The lists on the side load while you scroll; the page text holds only the first rows.
4. Open three to seven characters, including the best by level and by EHP. Check the maximum hit too: some EHP values are conditional. Note support gems, items with mods, tree, ascendancy and weak spots. Keep the URLs as references. The character page offers a PoB import code; save one or two for the calculation. Do not load them here: Part B uses the engine at the same time.
5. Read two or three current guides for the reasons behind the choices: rotation, mechanics, known problems. If none can be read, work the rotation out from the gem texts and the reference characters, and say so.
6. List what the popular builds do badly: uncapped resistances, low Life, unused Spirit, empty anoint or jewel sockets, supports of a lower tier, conflicting scaling. These are the cheapest improvements.

Read ladder numbers carefully:

- A "main skill" on poe.ninja is any skill with enough supports. Shares therefore add up to more than 100% and include secondary copies.
- Its DPS is also a PoB number, with the same blind spots. A missing DPS usually means that PoB cannot add the skill up.
- Resistances, Life and Spirit on the site **leave out the campaign rewards**: 10 points of each elemental resistance, 20 and 5% Life, 100 Spirit in 1.0. Add them before you call a character uncapped. A build loaded in PoB has the fixed rewards already. Spirit on the site is the unreserved amount.
- The gem level on a gem does not include bonuses from items.
- PoB settings differ between characters, so their DPS values are not comparable.
- Popularity shows what is available and playable, not what is best.

If the skill is hardly played, there is no consensus to copy. Take the closest archetype (same weapon, damage type and defence) as the baseline and say so.

## Part B: patches and PoB

1. Find the newest PoE2 version and hotfix, and read everything from the last major patch on. Hotfixes are separate posts; read them all. Look for changes to the skill and its supports, the class and its ascendancies, the weapon type, Spirit skills, uniques worn on the ladder, and the rules for defences, resistances, leech, ailments, auras, banners and charges.
2. Check that each support gem still exists: lists on poe2db and the results of `search_gems` contain gems that the patch removed. A removed gem has no tier on poe2db.
3. Take the current numbers of the skill from poe2db: damage per gem level, rates, durations, limits, requirements, hidden stats. Collect the same for everything else the calculation will compare: supports, Spirit skills with their cost, ascendancy notables, weapon bases, runes, charms, and the ladder's uniques.
4. Note the PoB release in use. It must be the latest one; SKILL.md, section 2, has the check and the switch.
5. Check whether PoB knows the skill:
   - `search_gems` finds the gem and its supports;
   - its numbers match poe2db at two or three gem levels;
   - `get_stats` gives a plausible DPS, and changing one modifier changes it by the expected amount;
   - `dataPatch` of `engine_info` shows which gaps of PoB the server fills in memory. The PoB app does not have these fixes, so the user will see other numbers there.
6. List the skill's known bugs from the official forum (`https://pathofexile2.com/community/search?q=…`), marked as player reports. Do not build on a bug that helps. Treat a bug that breaks the rotation as a limit of the build.

Take general rules, such as the resistance penalty or the number of sockets, from the keyword's page on poe2db, and check them against the patch notes: these pages can describe an older patch.

If sources disagree, patch notes beat poe2db, and poe2db beats guides. Say which number is used and why, also when PoB differs.

## Review

One round, before any calculation. The reviewer gets `research.md` with its source links, opens the pages again and checks:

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
- supports with shares for each skill that PoB may not calculate;
- gear by slot: uniques and the share of rares, and the bases and mod families of the rares with their counts;
- leveling skills and uniques that the guides name;
- sources with game, patch and date.

Set the targets above the ladder's median and below its best. Capped elemental resistances come first, then Life or Energy Shield, EHP, maximum physical hit, Chaos Resistance, movement speed, and recovery that covers the costs of the skills.
