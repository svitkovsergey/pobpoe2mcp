# Permanent campaign rewards (PoE2 1.0.0)

Checked 2026-12-14 against poe2db, the Maxroll 1.0 guide, the official 1.0.0 patch notes and `Data/QuestRewards.lua` of PoB-PoE2 v0.26.0. Data of that patch only: check it again after a new patch or PoB release. How to use it: [calculation.md](calculation.md#campaign-choices).

## Choices

No option changes damage directly. "Zone" is the area level at which the reward becomes available. `QuestRewards.lua` in PoB has other levels, 51 and 52 for Act 4; poe2db shows 46 and 47.

| Act | Source (zone) | Options | What decides |
|---|---|---|---|
| 2 | Clan relics, altar in Valley of the Titans (21) | +1 charm slot and 30% charm charges gained / +1 charm slot and 30% charm duration | Both give the slot. PoB calculates neither charge rate nor uptime |
| 3 | Venom Draught, Venom Crypts (35) | 25% stun threshold / 30% elemental ailment threshold / 25% mana regeneration | Channelled skills lose the channel to a stun. Mana is worthless with Blood Magic |
| 4 | Tribal Medicine, Shark Fin (46) | Kaom: 30% Armour, Evasion and Energy Shield / Rakiata: 15% of Armour applies to elemental damage, Deflection equal to 12% of Evasion, 12% faster Energy Shield recharge | Measure EHP; the answer can change between stages |
| 4 | Tawhoa's Test, Halls of the Dead (47) | +5 Dexterity / +5% Lightning Resistance | Resistance until it is capped, then whatever the attribute gives |
| 4 | Tasalio's Test (47) | +5 Intelligence / +5% Cold Resistance | Same |
| 4 | Ngamahu's Test (47) | +5 Strength / +5% Fire Resistance | Same; Strength also gives Life |
| 4 | Goddess of Justice, Abandoned Prison (46) | 30% Life recovery from flasks / 30% Mana recovery from flasks | Follow the resource that pays for skills |

**Changing a choice.** Two 1.0 guides and a news site that refers to a GGG post say every choice can be changed on the passive tree screen (icon in the ring around the class portrait). The official patch notes do not mention it, and no source names a price. Not confirmed; if a decision depends on it, list it as an in-game check.

## Fixed rewards

| Act | Stats (zone) | Passive points |
|---|---|---|
| 1 | +10% Cold Resistance (2), +30 Spirit (11), +20 Life (15) | 4 |
| 2 | +10% Lightning Resistance (30) | 4 |
| 3 | +10% Fire Resistance (37), +30 Spirit (40) | 4 |
| 4 | 5% Mana (46) | 4 |
| 5 | 5% Life (55), +40 Spirit (58) | 4 |
| 6 | none | 4 (zones 63 and 65) |

Total: 24 weapon set passive points, 100 Spirit, 10% to each elemental resistance, +20 Life, 5% Life, 5% Mana. At level 60 all stats and Spirit are available; the last 4 points may not be.

## Traps in PoB 0.26

- All eight choices default to "Nothing", so a build silently misses them.
- All nine fixed stat rewards are on at any level, also in a loaded import code that does not set them.
- The tools count quest points by character level, with PoB's act table: 4 points from level 12, 8 from 28, 12 from 44, 16 from 51, 24 from 62. `availableAtLevel` and `remaining` follow it. If the campaign is finished earlier, pass `points` = level − 1 + 24 + extra points to `optimize_tree`.
- **Seven Pillars (Qimah)** is still in the list, but the 1.0.0 patch notes remove it. Leave it at "Nothing".
- Two sources have old names: the 5% Life and +40 Spirit are listed under Interlude 2 and 3; in 1.0 they come from Act 5.
- PoB does not save an option that equals its default. Explicit values disappear when the build is saved again.
- The values of the Act 2 relic and of Tribal Medicine contain a line break and a tab. Copy them from `list_config_options`.

## Not in PoB

- Expedition Remnants, after the campaign: +1 passive point, +5% to all elemental resistances, +10 Spirit, 5% Life and Mana. Martyr of the First Edict: +1 passive point.
- Sulphite Potion (+10% Lightning Resistance): sources disagree on whether it is permanent.
