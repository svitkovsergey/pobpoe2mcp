# Deliverables

Put everything into `builds/<class>-<skill>/` in the user's project, or where the user wants it. If that folder already holds a build, do not overwrite it: take a new name and tell the user. Deliver the final state only: no working copies, no superseded numbers.

| File | Contents |
|---|---|
| `README.md` | Summary, versions, main table, assumptions, in-game checks, index |
| `research.md` | Meta, patches, sources, result of the data review |
| `final_95.md` | Full layout of the final build with all three gear sets |
| `leveling.md` | Campaign route to the first full build |
| `stage_<level>.md` | Layout of each earlier stage |
| `uniques.md` | Unique item recommendations |
| `measurements.md` | Log of all tests, the chain from the baseline, the audit, result of the calculation review |
| `<build>.xml`, `<build>.pob.txt` | PoB file and import code (`save_build`, `export_code`) for each stage, and for `final_95`, `final_95_starter`, `final_95_ceiling` and, if there is one, `final_95_uniques`. A second scheme repeats these files with its name as prefix, such as `dual_final_95` |
| `baseline.xml`, `profile.json`, `control.json` | To repeat the calculation |
| `index.html` | Build page |

`95` stands for the final level ([SKILL.md](../SKILL.md#1-input)).

Mark every number that rests on a limit with its [limit tag](audit.md#verified-claims). Write for a player who wants to understand the build, not only copy it. Be brief: cut what carries no decision, number or reason.

## Reasons

Every choice carries a short comparison next to it, in the layouts and on the page: what was chosen, what it was compared with, and the result. This covers support gems, setup skills, Spirit, ascendancy, weapon base, items by slot, uniques, key passives, the anoint, jewels and runes.

- One line, or a table of three or four rows: the choice and its two or three closest or most popular alternatives, each with the difference in per cent in the boss profile. Add the cost in defence if it matters, as one number.
- Outcome only: no order of tests, no intermediate states, no "first we tried".
- Every number comes from `measurements.md` and can be reproduced on the final build. If an alternative was not measured, leave it out.
- If a stronger alternative was rejected, say why in a few words.
- A support chosen by the ladder shows its ladder share and the date instead of a measured gain, with **(ladder)**. If the ladder prefers a different support from the measured one, one line says so.

The format:

> **Heavy Swing.** Instead of it: Brutality II −2.2%, Rapid Attacks II −9.9%. Rageforged II shows +11.1%, but spends the Rage that the build counts on.

## Support order

For each skill of the final build, ascendancy, Spirit and triggered skills included, `final_95.md` and the page give its supports in the [order to socket them](calculation.md#support-order), each with a why of one short clause with one number. In `final_95.md` name the method once below the table; on the page the wording of the rows is enough. The comparison with alternatives from [Reasons](#reasons) stays next to it.

| Order | Support | Why |
|---|---|---|
| 1 | `<support>` | Enables `<mechanic>`; without it `<measured number>` |
| 2 | `<support>` | +`<x>`% boss on top of 1 |
| 3 | `<support>` | +`<x>`% boss on top of 1–2; for clear take `<support>` (+`<y>`%) |
| `<n>` | `<support>` | −`<x>`% boss without it (remove one) |
| `<n>` | `<support>` | On `<x>`% of `<sample>`, `<date>` **(ladder)** |
| – | Empty | `<reason>`, such as "the ladder leaves it empty (top support 2%)" |

## README.md

1. The build in a paragraph: where the damage comes from and why this ascendancy.
2. Versions in one line: game patch, PoB release and tree, pobpoe2mcp (`serverVersion`), league, date. Below it, what the server's data patch changes and what looks different in the PoB app.
3. Main table, one row per stage and gear set: boss average, long fight average, clear average, pessimistic boss average, Life or Energy Shield, EHP, maximum physical hit, resistances, movement speed, weapon DPS, skill level. Below it the four profiles in full, and the headline without the most expensive item.
4. All manual assumptions: value, reason, sensitivity.
5. Permanent campaign choices: act, quest, what to take, one measured number; what PoB does not model.
6. In-game checks: what to test, and what each answer would change.
7. Legend of the limit tags.
8. Index, and the command that repeats the verification.

## Layouts (`final_95.md`, `stage_<level>.md`)

- **Numbers**: all profiles, damage by part, defence, recovery balance.
- **How it works**: the rotation step by step, and what happens if a step is skipped; weapon sets; each layer of defence; the resources; mechanics without which the build cannot be played.
- **Setup**: skills with their support gems (in `final_95.md` in [socketing order](#support-order); stages list them as socketed), Spirit, tree with the order of nodes, ascendancy with its order, items by slot as [gear recommendations](#gear-recommendations), runes, flasks, charms.
- **Why**: the comparison for each choice (see [Reasons](#reasons)), and where it departs from the ladder. Say if a choice is forced by level, availability or a bug.
- **Next** (stages only): what changed since the previous stage, and the next upgrades in order of gain for their cost.

`final_95.md` also has the sensitivity table and a section **"What PoB does not calculate"**.

## Levels 1 to 60

`leveling.md` should fit on one page. Use the [tested route](progression.md) and stop at the first full build. Keep detailed measurements in the log:

- the **Leveling** section below;
- key non-unique items, with their level;
- ordinary point ranges by act, the first useful branches in order, attribute choices and any refunds;
- when to take the ascendancy, and the order of its nodes;
- permanent campaign choices: where, and what to take.

**Leveling** ([how to fill it](leveling-section.md)). The build page shows the same tables under Progression.

| Levels | Skill gems | Supports, in socketing order | Why |
|---|---|---|---|
| 1–`<N>` | `<leveling skill>` | `<support A>`, `<support B>` from `<level>` | `<clear +X% against <alternative>>` |
| `<N+1>`–`<first full build>` | `<main skill>` | `<support C>`, `<support A>`, `<support D>` | `<the switch: main skill +X% clear at <N>>` |

| Unique (required level) | Slot | Use in levels | Price, league, date | What it gives here |
|---|---|---|---|---|
| `<unique> (<level>)` | `<slot>` | `<level range>` | `<≤ 10 ex, league, date>` | `<clear +X% against a level <N> rare>` |

If no unique qualifies: "No budget unique is verified for this build."

## Unique items (`uniques.md`)

This file is required even if the answer is "none". One row per slot and candidate:

| Slot | Unique (level) | Worn on the ladder, price, date | What it does here | Measured against the rare | Stage | Verdict | Cover the lost stats with |
|---|---|---|---|---|---|---|---|

- Give the gain in damage and the change in Life, EHP and resistances, before and after the repair.
- Mark effects that PoB does not parse with **(estimate)** and show the formula.
- Include popular uniques that turn out weaker, with the number. Players will ask about them.
- Add a shopping list by stage. State only prices that you have looked up, with the date.

## Gear recommendations

One table for each gear set (starter, realistic, ceiling), on the page and, as the items of Setup, in `final_95.md`; the exact items stay in the `.xml`. The page opens on the realistic set, the main one. One row per slot: the weapons of each weapon set, off-hand, helmet, body armour, gloves, boots, belt, amulet and each ring; jewels, charms and flasks only if the set uses them, one row each.

| Slot | Base or unique | Look for, in order | Why |
|---|---|---|---|
| `<slot>` | Rare `<base>` | `<mod family>` ~`<value>`, `<mod family>` ~`<value>`, `<resistance>` to the cap | +`<x>`% boss against `<next best base>` |
| `<slot>` | `<unique>` (`<share or price>`, `<date>`) | `<the roll that matters>`, or – | −`<x>`% boss without it |
| `<slot>` | Rare `<base>` | `<mod family>` ~`<value>`, … | `<base>` on `<n>` of `<N>` characters, `<date>` **(ladder)** |

- **Base or unique**: what the set's `.xml` has in the slot. Where PoB measures no difference between bases, take the base most common on the ladder ([research.md](research.md#part-a-the-meta-on-poeninja)).
- **Look for**: three to five mod families of that item, in the order of the [mod priorities](calculation.md#gear-sets); name the target that a defensive mod holds. Give rough values rounded from the set's item, not exact rolls; each must be a value that the base can roll at that item level.
- **Why**: one short clause with one number in the boss profile: for a rare, the difference against the next best base, or what its first mod family adds if the bases do not differ; for a unique, the difference against the rare; or, where PoB cannot measure the choice, the ladder share or count with the date and **(ladder)**.
- **Uniques** show availability next to the name: the share of the sample or a looked-up price, with the date. One that the realistic set depends on shows in Why what is lost without it, against a rare of the set's quality ([uniques.md](#unique-items-uniquesmd)).
- **The ladder**: where its most common choice in a slot differs and PoB measures it worse, one line below the realistic table names those slots: "Ladder: `<choice>` on `<x>`% (`<date>`), here −`<y>`%; …". The other sets keep these in `final_95.md`.
- **Starter** rows can be bought cheaply or found: common bases, low to middle tiers, a unique only if the build needs it, with its price. **Realistic** rows stay at the level of good ladder characters. **Ceiling** rows give the best-in-slot direction: best tiers and the strongest uniques.

## Build page

One self-contained, interactive HTML file, `index.html` in the build folder, for someone who wants to play the build: final decisions, final numbers, and a short comparison for each choice. If a section can go without losing a decision or a number, leave it out.

1. **Header**: boss average as the headline; next to it the long fight average, labelled "for long fights", and the clear and pessimistic boss averages; the assumption that matters most, and one line with the game patch, PoB version, pobpoe2mcp version and date.
2. **How to play**: the rotation and what must not be skipped.
3. **Skills** with their support gems in the [socketing order](#support-order) of the final build, Spirit, weapon sets.
4. **Tree and ascendancy** in the order of allocation.
5. **Gear recommendations** for the three gear sets ([format](#gear-recommendations)), and the upgrade order. Next to the headline: the result without the most expensive item. If there is a second scheme or an expensive variant, one comparison table and which to take at which budget.
6. **Unique items**: what to take and what to skip, one number each.
7. **Progression** by act and stage, with the **permanent campaign choices** (act, quest, what to take, one number). Show the next passives, gem changes, resource requirements and gear upgrades for the selected step.
8. **Assumptions** that could change a decision, and **what to check in the game**.
9. **Import codes** with copy buttons.
10. **Sources**: links with game, patch and date.

Put the comparison from [Reasons](#reasons) next to each choice in sections 3 to 6. Show the [limit tags](audit.md#verified-claims) as small muted labels, with one legend in section 8.

Keep these in the `.md` files; the page neither retells them nor refers to them:

- comparisons of PoB versions, and what changed between them;
- the course of the work: baseline, chain of factors, audit, earlier numbers, test runs;
- alternatives beyond the two or three in each comparison, except popular uniques to skip;
- the full sensitivity table;
- how the calculation, the data patch or the server works.

Make it readable on a phone and in light and dark mode, and load nothing from other hosts. It must work when opened from disk (`file://`), including the copy buttons: if the browser blocks the clipboard, select the code instead.

Drive the stage, budget and boss/clear selectors from the same verified records as the tables and imports. Show which support or weapon changes. Label what the displayed DPS counts, the main condition and any competing use of the same time or resource. Give the shortest path from copying the code to importing it in PoB.

For a visual guide, embed available icons and a zoomable tree with node details. Highlight earlier and newly allocated nodes separately. A numbered step should reveal the connected path up to that point. Include small nodes, sockets and keystones in the lookup. Keep ascendancy points separate. If art or coordinates are unavailable, provide an ordered, searchable list with names and effects. Keep readable labels alongside icons.

- **If you are Claude and have an artifact tool**, publish the file as an artifact, private to the user, and put the link into the final message.
- **Otherwise** put the absolute path of `index.html` into the final message, and open the file in a browser if you can.

## Last check

- The [verified-claims gate](audit.md#verified-claims) has passed.
- Every number of a delivered build matches the verification output; every comparison matches `measurements.md`.
- The page contains nothing from the list of what to keep out.
- All links open and lead to PoE2 pages.
- Each `.pob.txt` loads to the same numbers as its `.xml`.
- Open a copy of the HTML alone with the network off when a browser is available. Check the phone layout, step controls and clipboard fallback. For each stage, budget and mode, compare the displayed links, tree IDs, numbers and copied code with that selection's verified files. Check for local paths and account data before describing the page as shareable. Say which checks could not run.
- Limits are stated as plainly as results.
