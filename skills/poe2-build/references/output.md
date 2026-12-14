# Deliverables

Put everything into `builds/<class>-<skill>/` in the user's project, or where the user wants it. Deliver the final state only: no working copies, no superseded numbers.

| File | Contents |
|---|---|
| `README.md` | Summary, versions, main table, assumptions, in-game checks, index |
| `research.md` | Meta, patches, sources, result of the data review |
| `final_95.md` | Full layout of the final build with all three gear sets |
| `stage_<level>.md` | Layout of each earlier stage |
| `uniques.md` | Unique item recommendations |
| `measurements.md` | Log of all tests, the chain from the baseline, the audit, result of the calculation review |
| `<build>.xml`, `<build>.pob.txt` | PoB file and import code (`save_build`, `export_code`) for each stage, and for `final_95`, `final_95_starter`, `final_95_ceiling` and, if there is one, `final_95_uniques` |
| `baseline.xml`, `profile.json`, `control.json` | To repeat the calculation |
| `index.html` | Build page |

Replace 95 if the user wants another final level.

Mark every number by origin: PoB, formula on PoB values, or manual estimate. Write for a player who wants to understand the build, not only copy it. Be brief: cut what carries no decision, number or reason.

## Reasons

Every choice carries a short comparison next to it, in the layouts and on the page: what was chosen, what it was compared with, and the result. This covers support gems, setup skills, Spirit, ascendancy, weapon base, items by slot, uniques, key passives, the anoint, jewels and runes.

- One line, or a table of two to four rows: the choice and its two or three closest or most popular alternatives, each with the difference in per cent in the boss profile. Add the cost in defence if it matters, as one number.
- Outcome only: no order of tests, no intermediate states, no "first we tried".
- Every number comes from `measurements.md` and can be reproduced on the final build. If an alternative was not measured, leave it out.
- If a stronger alternative was rejected, say why in a few words.

> **Heavy Swing.** Instead of it: Brutality II −2.2%, Rapid Attacks II −9.9%. Rageforged II shows +11.2%, but spends the Rage that the build counts on.

## README.md

1. The build in a paragraph: where the damage comes from and why this ascendancy.
2. Versions in one line: game patch, PoB release and tree, pobpoe2mcp (`serverVersion`), league, date. Below it, what the server's data patch changes and what looks different in the PoB app.
3. Main table, one row per stage and gear set: boss average, clear average, pessimistic boss average, Life or Energy Shield, EHP, maximum physical hit, resistances, movement speed, weapon DPS, skill level. Below it the three profiles in full.
4. All manual assumptions: value, reason, sensitivity.
5. In-game checks: what to test, and what each answer would change.
6. Index, and the command that repeats the verification.

## Layouts (`final_95.md`, `stage_<level>.md`)

- **Numbers**: all profiles, damage by part, defence, recovery balance.
- **How it works**: the rotation step by step, and what happens if a step is skipped; weapon sets; each layer of defence; the resources; mechanics without which the build cannot be played.
- **Setup**: skills with their support gems, Spirit, tree with the order of nodes, ascendancy with its order, items by slot with mods and tiers, runes, flasks, charms.
- **Why**: the comparison for each choice (see [Reasons](#reasons)), and where it departs from the ladder. Say if a choice is forced by level, availability or a bug.
- **Next** (stages only): what changed since the previous stage, and the next upgrades in order of gain for their cost.

`final_95.md` also has the sensitivity table and a section **"What PoB does not calculate"**.

## Unique items (`uniques.md`)

This file is required even if the answer is "none". One row per slot and candidate:

| Slot | Unique (level) | Worn on the ladder | What it does here | Measured against the rare | Stage | Verdict | Cover the lost stats with |
|---|---|---|---|---|---|---|---|

- Give the gain in damage and the change in Life, EHP and resistances, before and after the repair.
- Mark effects that PoB does not parse with **(estimate)** and show the formula.
- Include popular uniques that turn out weaker, with the number. Players will ask about them.
- Add a shopping list by stage. Do not state prices that you have not looked up.

## Build page

One self-contained HTML file for someone who wants to play the build: final decisions, final numbers, and a short comparison for each choice. If a section can go without losing a decision or a number, leave it out.

1. **Header**: boss, clear and pessimistic boss average, the assumption that matters most, and one line with the game patch, PoB version, pobpoe2mcp version and date.
2. **How to play**: the rotation and what must not be skipped.
3. **Skills** with their support gems, Spirit, weapon sets.
4. **Tree and ascendancy** in the order of allocation.
5. **Items** of the three gear sets by slot, and the upgrade order.
6. **Unique items**: what to take and what to skip, one number each.
7. **Stages**: what to run at each level, with its numbers.
8. **Assumptions** that could change a decision, and **what to check in the game**.
9. **Import codes** with copy buttons.
10. **Sources**: links with game, patch and date.

Put the comparison from [Reasons](#reasons) next to each choice in sections 3 to 6.

Keep these in the `.md` files; the page neither retells them nor refers to them:

- comparisons of PoB versions, and what changed between them;
- the course of the work: baseline, chain of factors, audit, earlier numbers, test runs;
- alternatives beyond the two or three in each comparison, except popular uniques to skip;
- the full sensitivity table;
- how the calculation, the data patch or the server works.

Make it readable on a phone and in light and dark mode, and load nothing from other hosts. **Publish it as an artifact**, private to the user, and put the link into the final message. If the session has no tool for that, deliver `index.html`.

## Last check

- Every number in the text matches the verification output.
- The page contains nothing from the list of what to keep out.
- All links open and lead to PoE2 pages.
- Each `.pob.txt` loads to the same numbers as its `.xml`.
- Limits are stated as plainly as results.
