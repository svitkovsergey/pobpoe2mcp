# Example: Cyclone Duelist, from request to import code

A complete run in the order of the workflow, shortened to inputs, decisions and numbers. The run was made on Path of Exile 2 1.0.0 Hotfix 9 with PoB-PoE2 v0.26.0, tree `1_0`, in December 2026; `final_95` and the numbers marked PoB 0.28.0 were measured again on PoB-PoE2 v0.28.0 (game 1.0.1) on 2026-12-24. Its supports outside Cyclone were chosen from the ladder on 2026-12-21. Look up the current versions for your own run. `final_95` has a sword that only the best ladder characters own; by the current rules it would be a variant ([section 6](#6-results)).

Tags such as **(assumption)** mark claims that rest on a limit; [audit.md](audit.md#verified-claims) has the legend.

## 1. Input

> Duelist, Cyclone. Standard league. Damage first, then speed, then survivability.

Class and skill are given, so nothing is asked. Stated defaults: three gear sets; stages 60, 75, 80, 90, 95; ascendancy by comparison. Standard had 54 Duelists, the highest at level 46, so the meta comes from the challenge league of the same patch, and the report says so.

## 2. Research

**Meta** (poe.ninja PoE2, Conquerors of Wraeclast, 2026-12-13)

| | |
|---|---|
| Sample | 22,507 Duelists, 8,589 of them with Cyclone (38.2%) |
| Ascendancy | Master at Arms 78.4% of all Duelists, Knight 21.3% |
| Support gems | Burgeon II, Close Combat II, Rapid Attacks II, Ancestral Call II, Momentum |
| Spirit | Herald of Blood 79.7%, Blood of the Arena 72.1%, War Banner 48.5%, Herald of Ash 38.9%, Attrition 35.1% |
| Weapon | One two-handed sword 84.3%; best seen 671 physical DPS |
| Top 100 by level, median | Life 2,109, EHP 6.1k; best EHP 18k |
| DPS | Not shown by poe.ninja for Cyclone: PoB does not add the skill up |

Weak spots found in seven characters: low Life, resistances below the cap, Chaos Resistance 13–29%, empty anoint and jewel sockets, slow boots worn for their ground effect.

**Patch and PoB.** The hotfixes after 1.0.0 do not touch the build; patch 1.0.1 raises the damage of the spin, and its data no longer has a pause after the channel ([section 9](#9-verification-and-import-codes)). PoB 0.28.0 has the gem natively. It calculates hits with both weapons, elemental ground on the spin, Melee and Area modifiers and the attack speed of War Banner, and takes the campaign rewards from quest nodes of the tree. It does not calculate:
- the 6 s empowered window and the cycle, with the real number of disk hits: covered by `rotation_dps`;
- the Bleeding bonus of Herald of Blood: filled in memory by the server (`dataPatch`).

## 3. The model

Cyclone has three stat sets: the spin, sand disks and blood waves. At gem level 20 they deal 72%, 31% and 218% of weapon damage. A short setup in weapon set 2 (Engage, then Gladiator's Prowess) grants both stances; for the next 6 s, Cyclone releases waves and disks.

| Part | From PoB | Rate |
|---|---|---|
| Spin | DPS of stat set 1 | – |
| Blood wave | Hit of stat set 3 | One per 0.62 s, scales with attack speed |
| Sand disk | Hit of stat set 2 | One per 0.333 s, 2 hits on a boss, 3 when clearing (possible: 1–8) |
| Bleeding | DPS of stat set 3, with the real number of wave hits | Keeps ticking during the setup |
| Setup | Time and damage of one use of each skill | 0.85 s, plus 0.25 s for placing the banner |

This is the server's `cyclone` profile. The main number comes from one call on the final build:

```json
{"tool": "rotation_dps", "args": {"profile": "cyclone", "scenario": "boss_opening", "surface": "shocked"}}
```

| | Spin | Waves | Disks | Bleeding | Setup | Sum |
|---|---|---|---|---|---|---|
| Peak in the window | 296,781 | 333,674 | 112,698 | 140,587 | – | 883,740 |
| Average of the 7.10 s cycle | 250,639 | 281,796 | 95,176 | 140,587 | 780 | **768,977** |

By hand for the waves: 159,604 per hit × 2.532 per second × 0.9142 (War Banner up 75% of the time, with its damage and attack speed) × 0.9286 × 0.9726 (Burgeon and Momentum ramp-up) ≈ 333,674; × 6 s ÷ 7.105 s ≈ 281,796. Shocked Ground adds to the spin only.

With Rage 30 and 20 s of Attrition the same build deals 840,967 (`boss`): the number for long fights.

**Profiles**

| | Boss (first 20 s) | Long fight | Clear | Pessimistic boss |
|---|---|---|---|---|
| Scenario | `boss_opening` | `boss` | `clear` | `pessimistic_boss` |
| Enemy | Pinnacle (Boss at 60 and 75) | Same | Same | Same |
| War Banner | Up 75% of the time | Same | Up | None |
| Rage | 24.4: from 0 to 30 at 4 per second | 30 | Maximum | 0 |
| Attrition (time the enemy has been in your Presence) | 10 s | 20 s | 0 s | 0 s |
| Burgeon and Momentum | With ramp-up | Same | Same | Same |
| Shocked Ground and Shock | 100% with Berek's Grip | Same | Same | None |
| Killed recently | No | No | Yes | No |
| Hits per disk | 2 | 2 | 3 | 2 |
| Distance | 1.5 m | 1.5 m | 1.5 m | 1.5 m |

Ground and Shock are two separate options: `surface` sets the ground, and `conditionEnemyShocked` in the build sets Shock. Builds without Berek's Grip run without both. The scenario `pessimistic_boss` turns both off by itself and is called without `surface`. Intimidate and Onslaught are off: nothing in the build provides them.

## 4. Decisions by measurement

Sections 4, 5, 7 and 8 come from the original run on PoB 0.26.0, except the numbers marked PoB 0.28.0. The consensus build with gear of the same quality was the baseline. The decisions below were measured in the long fight profile; use the boss profile in your run. The chain from the baseline to the build before the audit:

| Step | Factor |
|---|---|
| Items: a slow Greatsword (same weapon DPS, more damage per hit) and the anoint | ×1.417 |
| Berek's Grip: Shocked Ground and Shock | ×1.345 |
| Support gems: Heavy Swing and Heft instead of Rapid Attacks II and Ancestral Call II | ×1.305 |
| War Banner and Attrition instead of Herald of Ash | ×1.380 |
| Tree, ascendancy, two Rubies with Rage | ×1.581 |
| **Total** | **×5.427** |

These factors come from the preceding PoB release and cannot be multiplied with the numbers below.

- **Master at Arms.** Knight was about 11% weaker in PoB. With the aura that PoB misses added **(estimate)**, it is about 2% stronger, but it loses 232 Life and the third weapon set.
- **No second banner.** The patch allows one banner of each type. Defiance Banner adds 16.5% EHP while it stands and lifts the maximum hit to 5,148, but no damage, and needs 30 Spirit with 18 free. Dropping Herald of Blood for it costs 4.0% on the boss.
- **Runes in the sword.** Perfect Iron Rune and Farrul's Rune of the Hunt: +15.3% together.
- **Last five passives.** Overwhelming Strike with its path, and Attack Damage: +12.6% on the boss.
- **Cost of Life.** Blood Price makes skills cost Life: 170 per second for Cyclone and 217 per setup. Leech returns 264 per second and regeneration 19.4, so 31% of the leech can be lost before the balance turns negative (PoB 0.28.0).

**Comparisons for the layout and the page** (final build, long fight average, difference if the alternative replaces the choice; PoB 0.28.0):

| Choice | Alternatives |
|---|---|
| Heavy Swing | Brutality II +0.3%, a tie; Rapid Attacks II −11.9%. Rageforged II shows +9.5%, but spends the Rage that the profile counts |
| Heft | Brutality II −0.1%, a tie; Rapid Attacks II −12.6%, Ancestral Call II −19.7% |
| Greatsword base | Next best of 15 bases −18.7% (PoB 0.26.0) |
| Berek's Grip | Without its Shocked Ground and Shock −19% |

On PoB 0.26.0 Brutality II lost 2.2% and 2.7%: its 50% less Elemental Damage cost more while the waves and disks also gained Shocked Ground.

## 5. Audit

Factors on the long fight average:

| Finding | Factor |
|---|---|
| Rage spent by a support and counted as full | ×0.899 |
| Banner uptime of 90% lowered to 75%; a second banner removed | ×0.964 |
| Disk hits on a boss from 3 to 2 | ×0.914 |
| Sword better than any on the ladder (810 physical DPS) replaced with 661 | ×0.788 |
| Distance from 1 m to 1.5 m | ×0.952 |
| Points freed from useless nodes | ×1.005 |
| **Total** | **×0.597** |

The audit removed 40% of the first result. That is why it is part of the workflow.

**Sensitivity** of the final build (boss average, PoB 0.28.0):

| Assumption | Change | Effect |
|---|---|---|
| Shock and Shocked Ground | No Shock / neither | −17% / −19% |
| Rage 24.4 | 30 / 15 / 0 | +4.5% / −7% / −20% |
| War Banner 75% | 100% / none | +9% / −26% |
| Disk hits 2 | 1 / 8 | −6% / +37% |
| Distance 1.5 m | 1 m / 2.5 m | +5% / −10% |
| Attrition 10 s | 20 s / 0 s | +5% / −5% |
| Momentum | Never active | −27% |
| Anoint available | No (long fight) | −8.9% |
| Setup 1.10 s | +0.1 s | −1.2% |

## 6. Results

| Build | Boss average | Long fight | Clear average | Pessimistic boss average | Life | EHP | Max physical hit | F/C/L/Chaos | Speed | Sword DPS / Cyclone level |
|---|---|---|---|---|---|---|---|---|---|---|
| `stage_60` | 90,810 | – | – | – | 2,530 | 9,261 | 2,805 | 75/75/75/26 | 119% | 473 / 18 |
| `stage_75` | 303,625 | – | – | – | 3,028 | 19,056 | 3,800 | 75/75/75/49 | 124% | 592 / 24 |
| `stage_80` | 396,935 | – | – | – | 3,322 | 16,065 | 4,331 | 75/75/75/59 | 124% | 629 / 25 |
| `stage_90` | 552,535 | – | – | – | 3,710 | 18,885 | 4,813 | 75/75/75/61 | 131% | 661 / 27 |
| `final_95_starter` | 251,898 | – | – | – | 3,229 | 12,638 | 4,155 | 75/75/75/28 | 122% | 506 / 24 |
| **`final_95`** | **768,977** | 840,967 | 896,135 | 360,169 | 3,878 | 19,323 | 4,953 | 75/75/75/61 | 131% | 661 / 27 |
| `final_95_ceiling` | 1,133,125 | – | – | – | 3,925 | 21,247 | 5,073 | 75/75/75/67 | 131% | 1,095 / 30 |
| `final_95_uniques` | 780,937 | – | – | – | 3,507 | 16,166 | 4,520 | 75/75/75/48 | 131% | 661 / 27 |

Sword DPS is without runes. Long fight, clear and pessimistic averages are shown for `final_95`, the only build shipped with this example and the only row measured on PoB 0.28.0; it also has the three Expedition Remnants. The other rows are from the original run. `stage_60` is the state right after the campaign: rares and Blood Price. Its first upgrade is Berek's Grip, or Wake of Destruction before it. EHP falls from 75 to 80 because the enemy changes from Boss to Pinnacle. The maximum hit of `final_95` is 1% short of the target of 5,000.

**Is the sword available?** Compare its physical DPS with the swords of the ladder: of 30 characters at level 88 and above, 1 has 661 or more and 9 have about 503 or more. By the [availability rule](calculation.md#gear-sets), the main build would take a sword of about 503, and `final_95` would be a variant next to it. That build was not measured here. Without the Shocked Ground and Shock of Berek's Grip the boss average of `final_95` falls to 619,243.

**Set of `final_95`**

| Part | Choice |
|---|---|
| Weapon set 1 | Rare Greatsword: Cyclone with Burgeon II, Close Combat II, Momentum, Heavy Swing, Heft |
| Weapon set 2 | Two Greentusk: Engage and Gladiator's Prowess |
| Weapon set 3 | Mace and shield: Shield Charge for movement |
| Spirit | War Banner, Attrition, Herald of Blood, Blood of the Arena |
| Uniques | Blood Price, Berek's Grip, Greentusk ×2 |
| Campaign | Every reward of acts 1–6 with the choices below, and the three Expedition Remnants |
| Ascendancy | Pit Fighter, Karui Artefacts, Manifold Master, Weapon Mastery: Conviction, Bait and Switch |

**Gear recommendations** for `final_95` ([format](output.md#gear-recommendations)). This run measured no mod priorities and read no bases from the ladder, so `<…>` marks what a run fills in; the other cells are measured above or in [section 7](#7-unique-items), as long fight averages, on PoB 0.28.0 unless marked. A run of its own uses the boss profile. The starter and ceiling tables have the same shape.

| Slot | Base or unique | Look for, in order | Why |
|---|---|---|---|
| Weapon set 1 | Rare Greatsword | `<mod family>` ~`<value>`, … | Next best of 15 bases −18.7% (PoB 0.26.0) |
| Weapon set 2 | Greentusk ×2 (64%, 2026-12-14) | – | +0.9% against a rare (PoB 0.26.0) |
| Helmet | Blood Price (22%, 2026-12-14) | – | Required: skills cost Life; it costs about 5% EHP (PoB 0.26.0) |
| Ring 1 | Berek's Grip (4%, 2026-12-14) | – | −19% without its Shocked Ground and Shock **(assumption)** |
| Gloves | Rare `<base>` | `<mod family>` ~`<value>`, … | `<base>` on `<n>` of `<N>` characters, `<date>` **(ladder)** |

**Supports of the other skills.** PoB measures little here: the setup skills only through their speed and Rage, the Spirit skills not at all. The rest comes from the ladder: poe.ninja, Conquerors of Wraeclast, Master at Arms with Cyclone, the site's default levels 90–98, 2,005 characters, 2026-12-21. For a skill that the site counts as a main skill, the sample is the characters that use it. Supports on these skills change no Spirit in PoB.

| Skill | Supports, in socketing order | Why |
|---|---|---|
| Engage | Rapid Attacks II, Rage III, Ancestral Call II, Charge Profusion II, Ancestral Advantage | Rapid Attacks II: −0.4% without it; Rage III: +0.2%, a faster setup below maximum Rage. The rest on 75%, 57% and 27% of 1,737 **(ladder)** |
| Gladiator's Prowess | Rapid Attacks II, Rage III, Ancestral Advantage, Eroding Sands, Uruk's Smelting | Rapid Attacks II: −0.8% without it; Rage III: +0.4%. The rest on 87%, 72% and 61% of 1,497 **(ladder)**; their Armour Break **(not calculated)**. Defensive Stance, 20%, moves no PoB output and drops out |
| Herald of Blood | Magnified Area II, Life Leech III, Sevira's Devotion, Maim, Stun II | On 94%, 84%, 55%, 54% and 42% of 1,507 **(ladder)**; none moves a PoB output |
| War Banner | Prolonged Duration II, Magnified Area II; three empty | On 13% and 10% of 2,005 **(ladder)**; no other support reaches a tenth of the sample |
| Attrition | Empty | The ladder leaves it empty: no support above 0.1% |
| Blood of the Arena | Empty | The ladder leaves it empty: Physical Mastery 2%, every other support under 1% |
| Shield Charge | Rapid Attacks II, Rage III, Hit and Run, Steadfast II, Relentless Stun | One character of the sample uses it, so the sample was widened to all 164 Duelists with it: 82%, 33%, 24%, 21% and 19% **(ladder)**; none moves a PoB output |

Against the earlier code, which had Defensive Stance and empty sockets, these supports add 0.5% to the boss average and 0.7% to the pessimistic one, all through Rage III (PoB 0.27.0). The numbers in sections 3 and 6 include them.

**Upgrades of the starter set:** Berek's Grip +30%; a sword of about 660 DPS with +3 to Melee skills, about +50%; gloves and amulet with +2 to Melee skills; the anoint +10.2%.

**Permanent campaign choices** (measured on `final_95` in the original run, one at a time; quest nodes since PoB 0.27)

| Act | Source | Take | Effect |
|---|---|---|---|
| 2 | Clan relics, Valley of the Titans | Charm slot and charm charges | Not calculated |
| 3 | Venom Draught | 25% stun threshold | Stun chance from a boss hit 49% → 40% |
| 4 | Tribal Medicine | 30% Armour, Evasion and Energy Shield (Kaom) | EHP +4.3%; the other option +2.1% |
| 4 | Tests in the Halls of the Dead | +5% Lightning and Cold Resistance, +5 Strength | Strength: +12 Life |
| 4 | Goddess of Justice | 30% Life recovery from flasks | Not calculated |

Together they raise EHP by about 5%; damage does not change.

**Levels 1–60**

| Level | Main skill | Stances | Weapons |
|---|---|---|---|
| 1–21 | Bloodied Blade or Sand Scour | From 14: Rending Dash, then Bloodied Blade | Two-handed sword |
| 22–30 | Cyclone | Rending Dash, Bloodied Blade, Cyclone | Two-handed sword |
| 31–60 | Cyclone | Engage, Gladiator's Prowess, swap, Cyclone | Two-handed sword; two one-handed swords in weapon set 2 |

Passives follow the tree of `stage_60` from the start, so nothing is refunded. Uniques on the way, by the stages in [section 7](#7-unique-items): Wake of Destruction for 22–60, Greentusk and Ryslatha's Coil from 31.

## 7. Unique items

All 285 uniques in PoB 0.26.0 for eight slots were tested on `final_95`. "Worn" is the share in a sample of 5,011 Master at Arms characters with Cyclone (poe.ninja, 2026-12-14). Unique swords were missing in PoB 0.26.0 and were equipped as text from poe2db; PoB 0.27.0 has 12 of them. Damage is the long fight average; all values are before the lost stats are repaired.

| Slot | Unique (level) | Worn | What it does here | Against the rare | Stage | Verdict | Cover the lost stats with |
|---|---|---|---|---|---|---|---|
| Belt | Ryslatha's Coil (31) | 3% | Raises maximum Physical Attack Damage, which helps the waves and the strongest Bleeding | +25.1% boss; Fire 58, Lightning 50, EHP −21% | From 31, best from 80 | **Best upgrade** | Resistance runes in boots and body armour |
| Boots | Wake of Destruction (16) | 41% | Shocked Ground | +44.9% at 60; speed −5 to −14 points | 22–60 | Until Berek's Grip | Cold runes in body armour and gloves |
| Ring | Berek's Grip (42) | 4% | Cyclone always counts as being on Shocked Ground. PoB does not parse the line; set by config **(assumption)** | +27%, +38% at 60 | From 60 | **Required** | Not needed |
| Helmet | Blood Price (51) | 22% | Blood Magic: skills cost Life | 0% damage, about −5% EHP and −14 Chaos | From 60 | **Required**: the build pays skill costs with Life | Chaos on body armour |
| Weapon set 2 | Greentusk (10) | 64% | Engage applies Parried on hit, so Parry is not needed | +0.9% | From 31 | **At least one** | Not needed |
| Belt | Mageblood (55) | 0.3% | Four permanent flask effects | +11.7%, EHP +14%, Life −276 | From 90 | Good, more defensive | Not needed |
| Body | Kaom's Heart (67) | 0.3% | +1,500 Life, no Spirit | −32.7%, EHP −16% | – | No: the banner and Attrition must be dropped | – |
| Sword | Hiltless (27) | 10% | Damage from your own Blood Loss; PoB does not calculate it | −75% at 60 | – | No | – |

`final_95_uniques` is `final_95` with Ryslatha's Coil, repaired with two resistance runes and one better boot mod. It misses the target for Chaos Resistance (50%) by a little, so it is a variant and `final_95` keeps the rare belt.

## 8. What PoB does not calculate

Berek's Grip's ground line, Parried, Bait and Switch, Blood Loss, the Spirit cost of Blood of the Arena (30 **(assumption)**), Glory, and what the ladder-chosen supports of the setup, Spirit and movement skills do beyond attack speed and Rage. Whether waves and disks also gain the element of the ground: PoB gives it to the spin only, as the skill text does **(assumption)**.

In the PoB app the files open with the same gear, tree, Life, EHP and resistances. Cyclone appears as three separate stat sets there, without the rotation; the wave and disk sets show PoB's own rate, with every disk hitting 8 times.

**To check in the game:** whether the stances survive the weapon swap, on which the whole rotation rests; Shock on pinnacle bosses; leech on bosses; the Spirit cost of Blood of the Arena; the anoint recipe.

## 9. Verification and import codes

Every file was loaded in a new `pob-cli` process, and all numbers matched the tables. `export_code` then gave one `.pob.txt` per stage and gear set.

The code of `final_95` is in [../assets/cyclone-final_95.pob.txt](../assets/cyclone-final_95.pob.txt). In PoB: Import/Export Build, paste, import. To check the engine, load it with `load_build(pob_code=…)`, and call `rotation_dps` as in section 3. On PoB 0.28.0 the averages are 768,977 for `boss_opening`, 840,967 for `boss` and 896,135 for `clear`, all with `surface` `shocked`, and 360,169 for `pessimistic_boss` without it. A newer PoB or data patch can change these numbers.

The tree of the run reached Greatsword (10048) and its jewel socket through a link that PoB 0.26.0 had and the game does not; PoB 0.27.0 no longer has it. The code above takes the real path through 57292, 30636 and 29997 and gives up two Strength nodes and one Armour node; the `final_95` numbers in sections 3 and 6 and those marked PoB 0.28.0 are those of this code. Other numbers are from the original run, which used the false link.

**From PoB 0.26.0 to 0.27.0**, for the code before the other skills got their supports. The campaign rewards moved from the configuration to quest nodes, and the code allocates them with the same choices: without the Remnants, Life, EHP and maximum hit came out exactly as before. The three Expedition Remnants, new in PoB, add 154 Life, 767 EHP, 162 maximum hit and 10 Spirit, and no damage. Damage changed for two reasons. War Banner now grants its attack speed, about 17% while it stands. Shocked Ground now adds only to the spin; on 0.26.0 the data patch gave it to the waves and disks too. Without the banner and the ground, `pessimistic_boss`, nothing changed: 320,969 on both.

| Average | PoB 0.26.0 | PoB 0.27.0 | Change |
|---|---|---|---|
| `boss_opening` | 651,142 | 684,429 | +5.1% |
| `boss` | 716,183 | 752,807 | +5.1% |
| `clear` | 754,003 | 805,976 | +6.9% |
| `pessimistic_boss` | 320,969 | 320,969 | 0 |

**From PoB 0.27.0 to 0.28.0**, for the current code of `final_95`. Life, EHP, maximum hit, resistances and speed are the same. At gem level 20 the spin deals 72% of weapon damage instead of 56%; waves and disks are unchanged. The game data no longer has a pause after the channel, so the cycle is shorter by about 0.3 s.

| Average | PoB 0.27.0 | PoB 0.28.0 | Change |
|---|---|---|---|
| `boss_opening` | 688,145 | 768,977 | +11.7% |
| `boss` | 752,853 | 840,967 | +11.7% |
| `clear` | 806,022 | 896,135 | +11.2% |
| `pessimistic_boss` | 323,100 | 360,169 | +11.5% |
