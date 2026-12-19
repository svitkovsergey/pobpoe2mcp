# Leveling section

The Leveling section tells the player what to play from level 1 to the first full build, which supports to socket first, and which cheap uniques pay off for this build. It is two small tables ([format](output.md#levels-1-to-60)); each row of the first is a bracket, a level range with one skill setup. The ladder shows endgame characters, so leveling choices are verified by measurement in PoB at their level. What cannot be measured is left out, not hedged with "probably". This is stricter than the [verified-claims gate](audit.md#verified-claims): the Leveling tables carry no limit tags.

Do it after the [stages](calculation.md#stages), on the [campaign checkpoints](progression.md) already built. If a bracket starts between checkpoints, build one at its first level. Log every measurement in `measurements.md`, then run the Leveling check of [audit.md](audit.md#checklist).

## Brackets and skills

1. Split the levels at the points where the skill setup changes: a new skill gem, the switch to the main skill, a new weapon set or resource. Three to five brackets are usual.
2. Candidates for a bracket: the main skill, the skills the main build needs anyway, and the leveling skills that the guides of the research name. Keep only gems the player can have at the bracket's first level: the level table on the gem's poe2db page gives the required level per gem level and the uncut gem it comes from. The checkpoint build must also meet the gem's attributes and Spirit.
3. Measure the candidates at the checkpoint in the clear and boss profiles, with the checkpoint's gear, gem levels and enemy. The switch to the main skill is the first checkpoint where it, with the supports available then, beats the leveling skill in both. If they disagree, switch at the clear winner's checkpoint and note the boss winner.

## Supports, in socketing order

For the damage skill of each bracket, order the supports by the [support order method](calculation.md#support-order) at the checkpoint, in the clear profile, because leveling is mostly clearing. Candidates are all compatible supports that exist in the current patch and are available by the bracket's last level. Repeat the first step in the boss profile; if it ranks differently, give both orders or name the swap.

A support that becomes available inside a bracket is measured at that level and gets "from level N" next to it.

The number of supports per skill is what the player can have at that level: check how support sockets are gained in the current patch with the [sources of the research](research.md#part-b-patches-and-pob), and do not assume the final build's count.

## Budget uniques

Candidates are uniques that matter for this build, never a general list of good leveling items:

- uniques from the [unique scan](calculation.md#uniques) of the final build whose required level falls inside the leveling range;
- uniques that the guides of the research recommend for leveling this skill;
- uniques the user names.

Keep one only if all of these hold:

- **Level.** Its required level is at or below the first level of its "Use in levels" range.
- **Benefit.** Equipped in place of the checkpoint build's own rare in that slot, it raises the clear or boss average by at least 10%, or fixes a measured resistance, attribute or recovery shortfall; its cost in Life and resistances is stated. 10% is the default; the user's own threshold wins. An effect that PoB does not calculate cannot be verified here: drop the item.
- **Price.** At most 10 Exalted Orbs unless the user names another cap. The price is the [poe.ninja](research.md#is-this-source-about-path-of-exile-2) value, which poe.ninja estimates from official trade listings; check the listing count. With few or no listings, check the official trade site in a browser tool if you have one; otherwise drop the item. Record each lookup in the build's `research.md` with URL, league and date.

## Budget

Gem candidates: one call per bracket. Supports: one call per socket plus one boss check per bracket. Uniques: two calls (clear, boss) per checkpoint, all candidates in each. When a cap is hit, keep the best so far and say what was not measured, as in the [limits](calculation.md#limits).
