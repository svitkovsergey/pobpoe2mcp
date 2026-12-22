# Atlas mechanics

Written for game version **1.0.0c** (client build 1.0.0.5.3), checked 2026-12-22. If `fetch` reports another version, check this page against the patch notes first; node texts always come from `atlas.py list`.

Marks: no mark = read in the game data or patch notes, or in agreement between several guides; **(one source)**; **(inferred)** = our conclusion from the texts; **(unknown)** = no source, or sources disagree; do not fill in a value.

## What the atlas affects

- The **core tree** gives waystones, tablets, rare and magic monsters, item rarity, map bosses, biome and city bonuses, and six minor contents: Shrines, Strongboxes, Essences, Azmeri Spirits, Rogue Exiles, Summoning Circles. No core node names Delirium, Abyss, Ritual, Breach or Expedition. One option of History of the Precursors adds a "League or Content modifier" to areas around a city when its Citadel Boss dies; whether that brings these mechanics is **(unknown)**.
- Each **mechanic tree** changes how its mechanic behaves, spreads and pays.
- **How often a mechanic appears** depends mostly on things outside the trees:

| Lever | Effect |
|---|---|
| Tablet of the mechanic | Adds the mechanic to a map; 10 uses |
| Waystone modifiers | 1–2 modifiers = 1 tablet slot, 3–5 = 2, 6 or more = 3 |
| Empty tablet slot | A chance of random content; how much is **(unknown)** |
| Map location | Maps near the hub of a mechanic have it and give points for its tree |
| Large Abyssal Ravines | Maps on them always have Abysses |
| Grand Mirror | Fog covers 10 maps |
| Rite of the Nameless | A chain of maps that all have Ritual Altars |

The base chance of each mechanic without tablets is **(unknown)**.

## Trees and points

| Tree | Points | Hub or source |
|---|---:|---|
| Core | 75 | Maps in the Precursor Fortress, quests, 1 per map with an Ancient Modifier, 3 per Arbiter kill |
| Ritual | 36 | Caer Tarth |
| Incursion (Atziri's Temple) | 36 | Vaal Ruins |
| Abyss | 35 | Well of Souls |
| Breach | 32 | Monastery of the Keepers |
| Delirium | 31 | Withered Willow |
| Expedition | 24 | Expedition bosses, 6 per pinnacle kill |

- The pinnacle boss of a mechanic gives 3 points for its tree, Expedition excepted. Only the owner of the map gets boss and Ancient Modifier points.
- More core points are available than the 75 needed.
- Ordinary nodes cannot be refunded. Options in choice nodes can be switched for free according to two guides; the 1.0 notes do not confirm it, so tell the player to check before relying on it.
- Five more core nodes are free; each unlocks by entering a certain unique map.
- Points from Precursor Towers: sources disagree, 0 or 2 **(unknown)**.

**Requirements** (`list` prints them): most of the core opens in steps: from the start; after the Eastern or Western Gateway; after an Enigma Chamber; after the Burning Monolith; after the Matriarch and Patriarch Halls; after the Fortress pinnacle boss. Mechanic trees have their own, such as closing the Abyssal Wounds, starting the Rite of the Nameless, activating a Grand Mirror or killing the pinnacle boss. `Applies to Level 70+ Areas` (or 75+) means that the node works only in areas of that level.

## Core order

| Priority | Nodes | Why |
|---|---|---|
| 1 | Eons of Contamination, Domination, Escalation | +10% waystones from bosses each; many more Magic and Rare monsters; unlock Irradiated and Overseer Tablets |
| 2 | Mutating Monsters, Adaptive Biology | Waystones, tablets and richer rares, which are also harder |
| 3 | Environment of the Exceptional | Tablets can become Rare and get +1 modifier |
| 4 | Precursor Influence, Spires of the Precursors | More Ancient Modifiers, so faster points |
| 5 | The Journey Ahead, Nemesis Rising | Rarity first; Effectiveness or extra rares once the character is strong |
| 6 | Matriarch's, Patriarch's and Divine Power | Tablet and waystone effect; 8% chance not to use up a tablet |

Guides agree on the first two rows; the order after that varies; one guide (Outputlag) puts row 4 first. History of the Precursors allows a fourth tablet in cities at 25% less tablet effect.

## Mechanics

F = more encounters, R = rewards, D = density or difficulty that also raises loot. The letters are **(inferred)** from the texts. Order: the consensus or best guide found, adjusted for requirements.

### Delirium

No node adds ordinary Mirrors to maps. The tree raises Grand Mirrors and the spread of fog.

| Node | Type | Note |
|---|---|---|
| Grand Mirror Chance (16 small) | F | 5% increased each, on boss kills in fog |
| Recurring Nightmares (choice) | F or D | +4 maps under fog, or +30% Deliriousness |
| I see your true nature now! | F, R | Shards can guarantee a Grand Mirror |
| Are you sure you want to do that? | F | Areas with a Grand Mirror also have a Delirium Mirror |
| There's nowhere to hide..., You thought you were free? | F | Fog on all maps around Simulacrums; 25% chance of an additional Simulacrum |
| Is this about me... or you? | R | Splinters from monsters in areas of level 75+ |
| You can't scare me anymore!, I know your childhood fears... | R | Emotions |
| You can't just wake up from this one. | R | Fog lasts longer |

- **Order** (Maxroll): You can't scare me anymore!, Is this about me... or you?, I see your true nature now!, Recurring Nightmares. All four have requirements, so the open nodes come first in practice **(inferred)**.
- **Tablets**: fog strength grows with the number of Delirium Tablets. Look for splinter stack size, more shards, more Fracturing Mirrors, slower fog.

### Abyss

| Node | Type | Note |
|---|---|---|
| Lord of the Pit (choice) | F or D | 20% chance of another Abyss; or 10% Effectiveness per closed pit; or scattered pits |
| From Below, Dark Depths | F, D | More pits |
| Stir the Swarm, Endless War | F | Nearby maps can become Overrun |
| Depths Chance (17 small) | F, R | 10% increased chance of Abyssal Depths each |
| Close to the Surface | D, R | Waystone modifiers and Abyss Tablets work in Abyssal Depths |
| Abyssal Ire | R, D | Boss in Abyssal Depths from level 78 |
| Shadow of Undeath | F | Influenced Rogue Exiles and Essences |
| Vile Treasures (choice) | R | Omens, Abyssal Eyes or Lineage Supports |
| Balance of Power (choice), Strange Aversions | R | Faction, and chests by faction |

- **Order** (one source): Lord of the Pit, From Below, Dark Depths, Stir the Swarm, Endless War, Sprawling Rupture, Dark Bloodlines, Unholy Influence; Balance of Power late, Armaments of Evil last. From Stir the Swarm on, most of these have requirements. For Abyssal Depths, take Close to the Surface and Abyssal Ire early **(inferred)**.
- **Options**: Vile Treasures: Omens (Maxroll). Lord of the Pit: Effectiveness for loot (Maxroll), the additional Abyss for frequency **(inferred)**. Balance of Power: guides disagree between Amanamu (Omens of Light) and Ulaman (currency chests); the best one at current prices is **(unknown)**.
- **Tablets**: additional Abysses, additional rares, Effectiveness per closed pit, chance of Abyssal Depths. The unique tablet Unforeseen Consequences makes a map Overrun.

### Ritual

No node adds Ritual to maps. The tree improves Tribute, Favours and the Rite of the Nameless.

| Node | Type | Note |
|---|---|---|
| Reborn in Shadow | D, R | More Magic and Rare revived monsters |
| Bring Forth the Unseen | D, R | Altars on Summoning Circles, with a boss |
| Tempting Offers, Magnanimous Offerings, Patient Devotion | R | Rerolls and deferring |
| Ongoing Chants | F | One more map in the Rite |
| Royal Tithe, Prayer and Pledge | F | Faster Audience with the King |
| Mysterious Rites | R | 8% chance of the Queen's Ritual, with 10 additional Omens |
| Traveller's Woe (choice), Spreading Darkness | R | Ritual type, and the uniques it steers to |
| Invigorated Sacrifices (choice) | R or D | More Favours or less Tribute penalty, both harder; or a small safe bonus |

- **Order** (Maxroll): Reborn in Shadow, Bring Forth the Unseen, Royal Tithe, Hour of the Nameless, Ongoing Chants, Umbral Gathering, Tempting Offers, Traveller's Woe.
- **Options**: Traveller's Woe: Tainted (Maxroll and Fubgun).
- **Tablets**: more than one Ritual Tablet adds an altar if the layout allows. Look for Tribute, rerolls, Omen chance, Rare or Magic revived monsters.

### Breach, Expedition, Atziri's Temple

Not researched in depth. Take node texts from `list`, and the order from current guides that you name as sources.

### Not in PoE2

**Delve** is not in the game. The closest in theme is **Abyssal Depths**, an underground area at the end of an Abyss; for a separate progression, Atziri's Temple or Expedition Logbooks. Both matches are **(inferred)**.

## Synergies

| Combination | Verdict |
|---|---|
| Delirium + Ritual | Good: Rituals revive Delirium monsters for Tribute (Maxroll) |
| Delirium + Abyss | Good loot, hard; for a filled atlas (Maxroll) |
| Abyss + Ritual | Compatible; no source describes an interaction **(unknown)** |
| Azmeri Spirits (core) | Used by Ancient Enmities in Ritual and I'm not alone anymore! in Delirium **(inferred)** |
| Rogue Exiles, Essences (core) | Used by Shadow of Undeath in Abyss **(inferred)** |
| Summoning Circles (core) | Used by Bring Forth the Unseen in Ritual **(inferred)** |

What competes is tablet slots, time and difficulty: fog, Effectiveness per pit and revived monsters add up. The fog timer stops during other encounters **(one source)**; for Abyss and Ritual this is not confirmed.

## Tablets and Atlas Master

- **Start**: any tablet of a requested mechanic; leave the other slots empty for random content **(inferred)**.
- **Steady state**: a waystone with 6 modifiers and three tablets. One of each brings three mechanics to one map **(inferred)**; three of a kind are strongest for one mechanic.
- **Master**: one at a time, changed freely before opening a map. Hilda's Ancient Inscriptions suits different tablets, Jado's Partial Translations three of a kind **(inferred)**. Whether Jado's Long Days raises league mechanics is **(unknown)**.

## Sources

[poe2db](https://poe2db.tw/us/Atlas_passive_skill) · Maxroll: [Delirium](https://maxroll.gg/poe2/resources/delirium), [Abyss](https://maxroll.gg/poe2/resources/abyss), [Ritual](https://maxroll.gg/poe2/resources/ritual), [1.0 patch notes](https://maxroll.gg/poe2/news/path-of-exile-2-1-0-full-release-patch-notes), [Delirium and Abyss strategy](https://maxroll.gg/poe2/currency/200-delirium-abyss-farming-strategy) · [Exiles Base](https://exilesbase.com/blog/poe2-atlas-progression-1-0) (Fubgun and others) · [AOEAH](https://www.aoeah.com/news/4955--poe-2-10-atlas-tree--map-farming-strategies-conquerors-of-wraeclast) (Abyss order) · [Outputlag](https://outputlag.com/guides/path-of-exile-2-atlas-passive-points/) · [Raiddex](https://raiddex.com/en/path-of-exile-2/guides/atlas-passive-tree) · [Path of Kalandra](https://www.pathofkalandra.com/poe2/atlas-tree)

No usage statistics for the PoE2 atlas were found.
