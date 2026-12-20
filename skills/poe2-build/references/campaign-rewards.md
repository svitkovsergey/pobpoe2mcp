# Permanent campaign rewards (PoE2 1.0)

Zones checked 2026-12-14 against poe2db, the Maxroll 1.0 guide and the official 1.0.0 patch notes; nodes checked 2026-12-20 against the passive tree of PoB-PoE2 v0.27.0. Check them again after a new patch or PoB release. How to use it: [calculation.md](calculation.md#campaign-choices).

Since PoB 0.27 every reward is a quest node of the passive tree: `search_nodes(type="quest")` lists them, `alloc_nodes` allocates them, and they cost no points.

## Choices

No option changes damage directly. "Zone" is the area level at which the reward becomes available.

| Act | Source (zone) | Node: options | What decides |
|---|---|---|---|
| 2 | Clan relics, altar in Valley of the Titans (21) | Clan Relics: Kabala Clan Relic (+1 charm slot, 30% charm charges gained) / Sun Clan Relic (+1 charm slot, 30% charm duration) | Both give the slot. PoB calculates neither charge rate nor uptime |
| 3 | Venom Draught, Venom Crypts (35) | Venom Draught: of Stone (25% stun threshold) / of the Veil (30% elemental ailment threshold) / of Clarity (25% mana regeneration) | Channelled skills lose the channel to a stun. Mana is worthless with Blood Magic |
| 4 | Tribal Medicine, Shark Fin (46) | Karui Lesson: Kaom's Lesson (30% Armour, Evasion and Energy Shield) / Rakiata's Lesson (15% of Armour applies to elemental damage, Deflection equal to 12% of Evasion, 12% faster Energy Shield recharge) | Measure EHP; the answer can change between stages |
| 4 | Tawhoa's Test, Halls of the Dead (47) | Tattoo of Tawhoa: +5 Dexterity / +5% Lightning Resistance | Resistance until it is capped, then whatever the attribute gives |
| 4 | Tasalio's Test (47) | Tattoo of Tasalio: +5 Intelligence / +5% Cold Resistance | Same |
| 4 | Ngamahu's Test (47) | Tattoo of Ngamahu: +5 Strength / +5% Fire Resistance | Same; Strength also gives Life |
| 4 | Goddess of Justice, Abandoned Prison (46) | Goddess of Justice: 30% Life recovery from flasks / 30% Mana recovery from flasks | Follow the resource that pays for skills |

**Changing a choice.** Two 1.0 guides and a news site that refers to a GGG post say every choice can be changed on the passive tree screen (icon in the ring around the class portrait). The official patch notes do not mention it, and no source names a price. Not confirmed; if a decision depends on it, list it as an in-game check.

## Fixed rewards

| Act | Stats (zone): node | Passive points |
|---|---|---|
| 1 | +10% Cold Resistance (2): Head of the Winter Wolf; +30 Spirit (11); +20 Life (15): Candlemass' Essence | 4 |
| 2 | +10% Lightning Resistance (30): Sisters of Garukhan | 4 |
| 3 | +10% Fire Resistance (37): The Flame Core; +30 Spirit (40) | 4 |
| 4 | 5% Mana (46): Eye of Hinekora | 4 |
| 5 | 5% Life (55): Mysterious Vial; +40 Spirit (58): Gemcrust Skull | 4 |
| 6 | none | 4 (zones 63 and 65) |

The two +30 Spirit rewards are the nodes Gemrot Skull and Gembloom Skull.

Total: 24 weapon set passive points, 100 Spirit, 10% to each elemental resistance, +20 Life, 5% Life, 5% Mana. At level 60 all stats and Spirit are available; the last 8 points may not be.

## After the campaign

Expedition Remnants: Uhtred's Boon (+10 Spirit), Vorana's Boon (+5% to all elemental resistances) and Medved's Boon (5% Life and 5% Mana) are quest nodes too. The +1 passive point of Expedition Remnants is not in PoB.

## Traps in PoB

- No quest node is allocated in a new build, and builds from PoB 0.26 or older have none: they miss every reward. `load_build` warns when a build has no quest node or still holds the campaign options of an older release, which do nothing now.
- Allocate only the rewards that a stage has reached.
- Goddess of Justice has two options with the same name. Pass a line of its stats as `variant` to `alloc_nodes`.
- The tools count quest points by character level, with PoB 0.27's act table: 4 points from level 16, 8 from 33, 12 from 46, 16 from 54, 20 from 61, 24 from 65. `availableAtLevel` and `remaining` follow it. If the campaign is finished earlier, pass `points` = level − 1 + 24 + extra points to `optimize_tree`.

## Not in PoB

- The passive point of Expedition Remnants. Martyr of the First Edict: +1 passive point.
- Sulphite Potion (+10% Lightning Resistance): sources disagree on whether it is permanent.
