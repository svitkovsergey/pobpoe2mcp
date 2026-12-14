# Example: Cyclone Duelist, from request to import code

A complete run in the order of the workflow, shortened to inputs, decisions and numbers. State of the run: Path of Exile 2 1.0.0 Hotfix 9, PoB-PoE2 v0.26.0, tree `1_0`, December 2026. Look up the current versions for your own run.

## 1. Input

> Duelist, Cyclone. Standard league. Damage first, then speed, then survivability.

Class and skill are given, so nothing is asked. Stated defaults: three gear sets; stages 60, 75, 80, 90, 95; ascendancy by comparison. The user also wanted a levelling plan. Standard had 54 Duelists, the highest at level 46, so the meta comes from the challenge league of the same patch, and the report says so.

## 2. Research

**Meta** (poe.ninja PoE2, Conquerors of Wraeclast, 2026-12-13)

| | |
|---|---|
| Sample | 22,507 Duelists, 8,589 of them with Cyclone (38.2%) |
| Ascendancy | Master at Arms 78.4% of all Duelists, Knight 21.3% |
| Support gems | Burgeon II, Close Combat II, Rapid Attacks II, Ancestral Call II, Momentum |
| Spirit | Herald of Blood 79.7%, Blood of the Arena 72.1%, War Banner 48.5%, Herald of Ash 38.9%, Attrition 35.1% |
| Weapon | One two-handed sword 84.3%; best seen 671 physical DPS, typical 490–560 |
| Top 100 by level, median | Life 2,109, EHP 6.1k; best EHP 18k |
| DPS | Not shown by poe.ninja for Cyclone: PoB does not add the skill up |

Weak spots found in seven characters: low Life, resistances below the cap, Chaos Resistance 13–29%, empty anoint and jewel sockets, slow boots worn for their ground effect.

**Patch and PoB.** The hotfixes after 1.0.0 do not touch the build. PoB 0.26.0 has the gem natively and its multipliers match poe2db. It does not calculate:
- the rate of blood waves and sand disks, the 6 s empowered window and the cycle: covered by `rotation_dps`;
- elemental ground under Cyclone, Melee and Area modifiers on 1.0 attack skills, dual-wield hits, the Bleeding bonus of Herald of Blood: filled in memory by the server (`dataPatch`).

## 3. The model

Cyclone has three stat sets: the spin, sand disks and blood waves. At gem level 20 they deal 56%, 31% and 218% of weapon damage. A short setup in weapon set 2 (Engage, then Gladiator's Prowess) grants both stances; for the next 6 s, Cyclone releases waves and disks.

| Part | From PoB | Rate |
|---|---|---|
| Spin | DPS of stat set 1 | – |
| Blood wave | Hit of stat set 3 | One per 0.62 s, scales with attack speed |
| Sand disk | Hit of stat set 2 | One per 0.333 s, 2 hits on a boss, 3 when clearing (possible: 1–8) |
| Bleeding | DPS of stat set 3, with the real number of wave hits | Keeps ticking during the setup |
| Setup | Time and damage of one use of each skill | 1.00 s |

This is the server's `cyclone` profile. The main number comes from one call on the final build:

```json
{"tool": "rotation_dps", "args": {"profile": "cyclone", "scenario": "boss", "surface": "shocked"}}
```

| | Spin | Waves | Disks | Bleeding | Setup | Sum |
|---|---|---|---|---|---|---|
| Peak in the window | 258,691 | 415,437 | 160,619 | 171,094 | – | 1,005,841 |
| Average of the 7.00 s cycle | 221,837 | 356,253 | 137,736 | 171,094 | 1,001 | **887,921** |

By hand for the waves: 203,860 per hit × 2.161 per second × 0.943 (War Banner, below) = 415,437; × 6 s ÷ 6.997 s = 356,253.

**Profiles**

| | Boss | Clear | Pessimistic boss |
|---|---|---|---|
| Enemy | Pinnacle (Boss at 60 and 75) | Same | Same |
| War Banner | 75% uptime, as a factor of −5.7% | Up | None |
| Rage | 30 | Maximum | 0 |
| Attrition (time the enemy has been in your Presence) | 20 s | 0 s | 0 s |
| Shocked Ground and Shock | 100% with Berek's Grip | Same | None |
| Onslaught, killed recently | No | Yes | No |
| Hits per disk | 2 | 3 | 2 |
| Distance | 1.5 m | 1.5 m | 1.5 m |

Ground and Shock are two separate options: `surface` sets the ground, and `conditionEnemyShocked` in the build sets Shock. Builds without Berek's Grip run without both. The scenario `pessimistic_boss` turns both off by itself and is called without `surface`. Each scenario measures its own setup: Onslaught shortens it to 0.89 s when clearing.

## 4. Decisions by measurement

The consensus build with gear of the same quality was the baseline. The chain to the first audited build, boss profile:

| Step | Factor |
|---|---|
| Items: a slow Greatsword (same weapon DPS, more damage per hit) and the anoint | ×1.417 |
| Berek's Grip: Shocked Ground and Shock | ×1.345 |
| Support gems: Heavy Swing and Heft instead of Rapid Attacks II and Ancestral Call II | ×1.305 |
| War Banner and Attrition instead of Herald of Ash | ×1.380 |
| Tree, ascendancy, two Rubies with Rage | ×1.581 |
| **Total** | **×5.427** |

The chain was measured on the preceding PoB release; its factors are valid for that release, and the absolute numbers are not mixed with those below.

- **Master at Arms.** Knight was about 11% weaker in PoB. With an estimate for an aura that PoB misses it is about 2% stronger, but it loses 232 Life and the third weapon set.
- **One banner.** Only one can be placed at a time, so War Banner stands alone.
- **Runes in the sword.** Perfect Iron Rune and Farrul's Rune of the Hunt: +15.3% together.
- **Last five passives.** Overwhelming Strike with its path, and Attack Damage: +12.6% on the boss.
- **Cost of Life.** Blood Price makes skills cost Life: 170 per second for Cyclone and 185 per setup. Leech returns 260 per second and regeneration 18.9, so 31% of the leech can be lost before the balance turns negative.

**Comparisons for the layout and the page** (final build, boss average, difference if the alternative replaces the choice):

| Choice | Alternatives |
|---|---|
| Heavy Swing | Brutality II −2.2%, Rapid Attacks II −9.9%. Rageforged II shows +11.2%, but spends the Rage that the profile counts |
| Heft | Brutality II −2.7%, Rapid Attacks II −10.9%, Ancestral Call II −18.8% |
| Greatsword base | Next best of 15 bases −18.7% |
| Berek's Grip | Without its Shocked Ground and Shock −22% |

## 5. Audit

| Finding | Factor |
|---|---|
| Rage spent by a support and counted as full | ×0.899 |
| Banner uptime of 90% lowered to 75%; a second, impossible banner removed | ×0.964 |
| Disk hits on a boss from 3 to 2 | ×0.914 |
| Sword better than any on the ladder (810 physical DPS) replaced with 661 | ×0.788 |
| Distance from 1 m to 1.5 m | ×0.952 |
| Points freed from useless nodes | ×1.005 |
| **Total** | **×0.597** |

The audit removed 40% of the first result. That is why it is part of the workflow.

**Sensitivity** of the final build (boss average):

| Assumption | Change | Effect |
|---|---|---|
| Shock and Shocked Ground | No Shock / neither | −15% / −22% |
| Rage 30 | 15 / 0 | −12% / −23% |
| War Banner 75% | 100% / none | +6% / −18% |
| Disk hits 2 | 1 / 8 | −8% / +47% |
| Distance 1.5 m | 1 m / 2.5 m | +5% / −10% |
| Attrition 20 s | 0 s | −9% |
| Anoint available | No | −8.5% |
| Setup 1.00 s | +0.1 s | −1.2% |

## 6. Results

| Build | Boss average | Clear average | Pessimistic boss average | Life | EHP | Max physical hit | F/C/L/Chaos | Speed | Sword DPS / Cyclone level |
|---|---|---|---|---|---|---|---|---|---|
| `stage_60` | 124,518 | 163,241 | 80,319 | 2,519 | 9,715 | 3,046 | 75/75/75/26 | 119% | 473 / 18 |
| `stage_75` | 429,495 | 508,425 | 183,795 | 3,016 | 21,090 | 4,131 | 75/75/75/49 | 124% | 592 / 24 |
| `stage_80` | 570,833 | 672,501 | 243,503 | 3,311 | 18,331 | 4,718 | 75/75/75/61 | 124% | 629 / 25 |
| `stage_90` | 788,824 | 921,176 | 343,756 | 3,698 | 21,378 | 5,252 | 75/75/75/61 | 131% | 661 / 27 |
| `final_95_starter` | 364,725 | 428,765 | 206,262 | 3,218 | 14,101 | 4,536 | 75/75/75/28 | 122% | 506 / 24 |
| **`final_95`** | **887,921** | 1,033,450 | 392,251 | 3,770 | 21,794 | 5,336 | 75/75/75/61 | 131% | 661 / 27 |
| `final_95_ceiling` | 1,655,389 | 1,924,206 | 741,385 | 3,913 | 24,089 | 5,538 | 75/75/75/67 | 131% | 1,133 / 30 |
| `final_95_uniques` | 1,110,723 | 1,291,131 | 500,750 | 3,494 | 18,253 | 4,932 | 75/75/75/48 | 131% | 661 / 27 |

Sword DPS is without runes. `stage_60` is the state right after the campaign, with rares only; Berek's Grip, or Wake of Destruction before it, is its first upgrade. The jump from 60 to 75 is mostly that ring and the better sword. EHP falls from 75 to 80 because the enemy changes from Boss to Pinnacle.

**Realistic set**

| Part | Choice |
|---|---|
| Weapon set 1 | Rare Greatsword: Cyclone with Burgeon II, Close Combat II, Momentum, Heavy Swing, Heft |
| Weapon set 2 | Two Greentusk: Engage with Rapid Attacks II; Gladiator's Prowess with Rapid Attacks II and Defensive Stance |
| Weapon set 3 | Mace and shield: Shield Charge for movement |
| Spirit | War Banner, Attrition, Herald of Blood, Blood of the Arena |
| Uniques | Blood Price, Berek's Grip, Greentusk ×2 |
| Ascendancy | Pit Fighter, Karui Artefacts, Manifold Master, Weapon Mastery: Conviction, Bait and Switch |

**Upgrades of the starter set:** Berek's Grip +27.5%; a sword of about 660 DPS with +3 to Melee skills, about +50%; gloves and amulet with +2 to Melee skills; the anoint +10.2%.

## 7. Unique items

All 285 uniques in PoB for eight slots were tested on `final_95`. "Worn" is the share among 5,011 Master at Arms characters with Cyclone. Unique swords are missing in PoB's database and were equipped as text from poe2db.

| Slot | Unique (level) | Worn | What it does here | Against the rare | Stage | Verdict | Cover the lost stats with |
|---|---|---|---|---|---|---|---|
| Belt | Ryslatha's Coil (31) | 3% | Raises maximum Physical Attack Damage, which helps the waves and the strongest Bleeding | +25.1% boss; Fire 58, Lightning 50, EHP −4.7k | From 31, best from 80 | **Best upgrade** | Resistance runes in boots and body armour |
| Boots | Wake of Destruction (16) | 41% | Shocked Ground | +42.7% at 60; speed −5 to −14 points | 22–60 | Until Berek's Grip | Cold runes in body armour and gloves |
| Ring | Berek's Grip (42) | 4% | Cyclone always counts as being on Shocked Ground. PoB does not parse the line; set by config **(estimate)** | +25% | From 60 | **Required** | Not needed |
| Helmet | Blood Price (51) | 22% | Blood Magic: skills cost Life | 0% damage, about −1.2k EHP and −14 Chaos | From 60 | **Required**: the build pays skill costs with Life | Chaos on body armour |
| Weapon set 2 | Greentusk (10) | 64% | Engage applies Parried on hit, so Parry is not needed | +0.9% | From 31 | **At least one** | Not needed |
| Belt | Mageblood (55) | 0.3% | Four permanent flask effects | +11.7%, EHP +3.1k, Life −276 | From 90 | Good, more defensive | Not needed |
| Body | Kaom's Heart (67) | 0.3% | +1,500 Life, no Spirit | −32.7%, EHP −3.7k | – | No: the banner and Attrition must be dropped | – |
| Sword | Hiltless (27) | 10% | Damage from your own Blood Loss; PoB does not calculate it | −41% at 31, −75% at 60 | – | No | – |

`final_95_uniques` is the realistic set with Ryslatha's Coil, repaired with two resistance runes and one better boot mod. It misses the targets for Life (3,500) and Chaos Resistance (50%) by a little, so it is a variant and the main set keeps the rare belt.

## 8. What PoB does not calculate

Berek's Grip's ground line, Parried, Bait and Switch, Blood Loss, the Spirit cost of Blood of the Arena (assumed 30), Glory, and the leech resistance of monsters.

In the PoB app the files open with the same gear, tree, Life, EHP and resistances. Cyclone appears as three separate stat sets there, without rotation, without damage from Shocked Ground and without the Melee and Area bonuses.

**To check in the game:** whether the stances survive the weapon swap, on which the whole rotation rests; Shock on pinnacle bosses; leech on bosses; the Spirit cost of Blood of the Arena; the anoint recipe.

## 9. Verification and import codes

Every file was loaded in a new `pob-cli` process, and all numbers matched the tables. `export_code` then gave one `.pob.txt` per stage and gear set.

The code of `final_95` is in [../assets/cyclone-final_95.pob.txt](../assets/cyclone-final_95.pob.txt). In PoB: Import/Export Build, paste, import. To check the engine, load it with `load_build(pob_code=…)`, and call `rotation_dps` as in section 3. The averages are 887,921 for `boss` and 1,033,450 for `clear`, both with `surface` `shocked`, and 392,251 for `pessimistic_boss` without it. A newer PoB or data patch can change these numbers.
