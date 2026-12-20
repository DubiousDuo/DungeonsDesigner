# Minecraft Dungeons 1 — Overhaul Project

**Project design report**  
**Last updated:** December 17, 2026  
**Status:** Concept development and technical investigation  

**Ratings added:** December 17, 2026, from what has been built and looked into so far. They are judgements, not guarantees.

**Re-rated:** December 17, 2026, after looking up the game's classes and functions (18.10). A move to Plausible means the game appears to have what is needed; nothing moved that way has been tried.

- **[Possible]**: done in game, or very close to something that was. "Built" means it works now.
- **[Plausible]**: the game seems to have what is needed, or we have done something nearby. Not tried.
- **[Unsure]**: depends on something not looked into yet, or that has given trouble.
- **[Unlikely]**: fights how the game is built, or needs new models we cannot make yet.

A rating on a heading is for the idea as a whole; items under it can differ.

What has been found out about the game is collected in section 18.


---

## 1. Project Vision

The goal is to turn Minecraft Dungeons 1 into a substantially deeper action RPG while preserving the accessibility and pick-up-and-play nature of the original game.

The overhaul should address several fundamental weaknesses:

- Too many weapons and equipment combinations are ineffective compared with a small number of dominant builds.
- Difficulty is frequently undermined by powerful weapon and enchantment combinations.
- Ranged combat lacks sufficient variety and meaningful equipment support.
- Equipment progression relies heavily on randomness.
- Character progression has relatively little depth.
- The existing endgame offers limited reasons to continue playing once the campaign is completed.

The intention is not to turn Minecraft Dungeons into an unnecessarily complicated RPG. New mechanics should create meaningful decisions and interactions rather than adding layers of arbitrary statistics.

A major design principle is to make more existing equipment viable, introduce new mechanics where appropriate, and give players additional ways to develop their characters.

## 2. Weapon and Equipment Balance **[Plausible]**

### 2.1 Weapon balance philosophy **[Possible]**

The current preference is to pursue **weapon evening** rather than wholesale flattening.

- **Evening:** Improve underperforming weapons until they become viable.
- **Flattening:** Reduce the effectiveness of dominant weapons.

Flattening is generally easier, but it risks making existing equipment feel worse. The preferred approach is to raise weaker weapons while selectively nerfing particularly excessive outliers.

The objective is to make weapon selection a meaningful choice rather than having a handful of weapons dominate almost every situation.

### 2.2 Ranged weapon overhaul

Ranged combat needs a broader rebalance involving several interconnected systems:

- Bow and crossbow weapon characteristics. **[Plausible]**
- Ranged-focused armor. **[Unsure]** *(new pieces need content)*
- Existing armor adjustments. **[Plausible]**
- Quiver artifacts. **[Plausible]**
- Generic ranged enchantments and effects. **[Plausible]**
- Weapon-specific roles and ammunition efficiency. **[Plausible]**

Simply increasing bow damage would not solve the underlying problem.

Potential weapon roles:

| Weapon category | Intended role | Rating |
|---|---|---|
| Power bows | High single-target damage, slower firing | Plausible |
| Shortbows | Sustained damage and faster attacks | Plausible |
| Longbows | Range and precision, weaker close-range handling | Unsure |
| Crossbows | Consistent damage delivery | Plausible |
| Explosive crossbows | Area damage and crowd control | Plausible |
| Multishot crossbows | Broad coverage and group damage | Plausible |
| Rapid-fire crossbows | Suppression and sustained attacks | Plausible |
| Utility bows | Marking, debuffs and other support effects | Unsure |

Two existing weapons illustrate the balance problem:

**Imploding Crossbow**

Its strength comes from combining crowd control, enemy grouping and area damage. It pulls enemies together and then delivers substantial explosion damage to everything caught in the effect.

The intention is to preserve its identity as a crowd-control weapon while reducing its ability to also eliminate entire groups effortlessly. **[Plausible]**

**Elite Power Bow**

Its strength comes from extremely high direct damage. Its identity should remain that of a powerful precision weapon, but with meaningful tradeoffs such as slower firing, weaker sustained damage output and limited area coverage. **[Plausible]**

### 2.3 Ranged armor and enchantments **[Unsure]**

Ranged combat should receive dedicated equipment support without making every ranged build dependent on a particular weapon.

Potential effects include:

- Faster draw speed. **[Plausible]**
- Improved ammunition conservation. **[Plausible]** *(was Unsure: the game already has effects that add arrows and bundle size)*
- Precision and marking bonuses. **[Unsure]**
- Quickdraw effects after dodging. **[Plausible]** *(the mod already sees rolls)*
- Improved quiver effectiveness. **[Plausible]** *(was Unsure: quivers are item classes of their own, and arrow damage has been changed)*
- Bonus damage against isolated or marked targets. **[Unsure]** *(characters have damage-received events; whether a script hears them is untried)*
- Suppression and debuff effects. **[Plausible]** *(was Unsure: ranged enchantments that freeze and poison already exist, and enchantment numbers have been changed)*

Ranged equipment should also provide utility to melee builds. For example, a player could mark or weaken an enemy with a bow before engaging it in melee.

### 2.4 Quiver system **[Plausible]**

Quivers are an important part of the ranged overhaul.

Different ammunition types could provide specialized effects, including elemental damage, control effects, debuffs and other utility. **[Unsure]** *(new ammo types; several arrow types already exist and reworking those is likely easier)*

Different weapon categories could also interact with quiver ammunition differently, particularly regarding consumption rates. **[Plausible]** *(consumption rates)*

The objective is to make quivers a meaningful part of ranged build construction rather than an afterthought.

## 3. Difficulty Rebalance **[Plausible]**

The overall game is considered too easy, particularly when using dominant weapon and enchantment combinations.

The solution should not simply be to increase enemy health, damage or population.

Potential difficulty improvements include:

- More intelligent enemy behavior. **[Unlikely]** *(AI is built into the game: no behaviour-tree files were found among its extracted files, so there is probably nothing of that kind to edit)*
- Better enemy compositions. **[Possible]** *(spawned mobs keep their AI)*
- Flanking and coordinated attacks. **[Unsure]** *(was Unlikely: the engine has a function for ordering a character to a spot, which a script could try on spawned mobs; their own AI may simply override it)*
- More dangerous combinations of support and elite enemies. **[Possible]**
- Increased enemy durability where appropriate. **[Plausible]**
- More meaningful encounter mechanics. **[Plausible]**
- Additional environmental threats. **[Plausible]**

Enemy difficulty should come from how encounters function, not exclusively from inflated statistics.

The Deflect enchantment should not become a blunt solution to excessive ranged damage. Ranged combat needs to be balanced through its own systems.

## 4. Movement and Stamina **[Possible, built]**

The existing rolling system could be replaced with a stamina-based movement system.

Proposed mechanics:

- Sprinting becomes available. **[Possible, built]**
- Players can perform multiple consecutive rolls. **[Possible, built]**
- Sprinting continuously consumes stamina. **[Possible, built]**
- Rolling consumes a larger amount of stamina immediately. **[Possible, built]**
- Repeated rolls become increasingly costly. **[Possible]** *(not built yet)*
- Exhaustion temporarily prevents sprinting and rolling. **[Possible, built]**
- Normal walking and combat remain available during exhaustion. **[Possible, built]**

Stamina should create movement decisions without making ordinary movement unnecessarily restrictive.

It could also interact with environmental conditions:

- Heat increases stamina consumption. **[Possible]**
- Cold reduces stamina regeneration. **[Possible]**
- Equipment and character progression can improve stamina management. **[Possible, built]** *(Acrobat, Quick Recovery, weapon weight)*

The exact exhaustion behavior and resource costs remain undecided.

## 5. Armor Equipment Slots **[Unsure]**

> **Looked up:** equipment sits in a map on the stash, from slot name to slot. The inventory screen goes through that map when it is set up, and which slot an item takes is decided by game code (`GetSlotTypeForItemType`), as is the saving. So a real new slot probably needs the game's own code to accept it. Our own boxes with our own storage, as the earlier test did, stays the likelier route. The test mod's survey step will read the slot map and the enchantment list in game.

The current armor system could be divided into three separate equipment slots:

1. Helmet
2. Chestplate
3. Boots

The intended specialization would be:

| Slot | Primary purpose | Rating |
|---|---|---|
| Helmet | Utility, ranged combat, artifacts and support | Unsure |
| Chestplate | Defense, health and damage resistance | Plausible |
| Boots | Mobility, stamina and evasion | Unsure |

This would provide more opportunities for equipment combinations and character specialization.

There is an indication that the game's underlying arrays may permit additional equipment slots, potentially up to approximately 255 entries. This is not yet a verified implementation capability. **[Unsure]** *(the 255 figure)*

The actual work may involve:

- Equipment enumeration and registration. **[Unsure]** *(the slot list is one of the game's numbered lists, and a script added to a different one for missions; whether the inventory code accepts a new slot is the question)*
- Inventory handling. **[Unsure]**
- Serialization and persistence. **[Possible]** *(tested in single player: a mod added keys to the character's progression keys while the game ran, they were saved, and it read them back after a restart; added fields are dropped, and no way to list keys has been found; the character's name held 16.7 million characters that a mod wrote and read back after a restart, which gives editable storage)*
- Equipment UI. **[Plausible]** *(a test added the boxes)*
- Drop generation. **[Plausible]** *(paks have changed amounts; a script should reach what drops)*
- Enchantment eligibility. **[Unsure]**
- Multiplayer synchronization. **[Plausible]** *(was Unsure: the chat has a client-to-server message function a mod might carry data on; untried. Send only what each side needs to apply)*

### 5.1 Armor enchantment slots **[Unsure]**

A major concern is accidentally tripling the number of available armor enchantments when splitting armor into three pieces.

The proposed solution is to give each armor piece one enchantment slot, preserving three selected armor enchantments across the character.

Two possible implementations remain under consideration:

- Each slot offers nine choices, providing greater player selection.
- Each slot offers three choices, retaining the original game's selection structure.

The nine-choice approach becomes particularly attractive if deterministic lapis-based enchantment acquisition is implemented.

Special restrictions should remain character-wide where appropriate. For example, Final Shout should not become stackable simply because it can now appear on multiple armor pieces.

Gilded equipment also needs consideration because it provides an additional enchantment. Its contribution to the overall enchantment budget has not been finalized.

### 5.2 Enchantment effectiveness **[Plausible]**

An initial idea was to reduce enchantment effectiveness to one-third of its current value.

However, this introduces difficulties for effects that do not operate through simple numerical bonuses. Final Shout, cooldowns and trigger-based effects cannot necessarily be scaled using a universal multiplier.

The more recent direction is to control enchantment availability through the equipment-slot redesign rather than relying on a universal effectiveness reduction.

### 5.3 Protection and damage reduction **[Plausible]**

Protection currently exhibits logarithmic or diminishing behavior when damage reduction effects are combined.

This needs investigation and correction.

The actual damage calculation and stacking behavior should be understood before changing the system. The objective is to make damage reduction predictable and useful without allowing excessive stacking.

## 6. Mining, Resources and Economy **[Plausible]**

A mining system would provide additional reasons to explore missions and collect resources.

Potential mechanics:

- Resource deposits distributed throughout maps. **[Plausible]**
- Mining deposits to obtain crafting materials. **[Plausible]** *(our own count)*
- Selling resources for emeralds. **[Possible]** *(was Unsure: a script added 100 emeralds to the wallet in game)*
- Trading with NPCs. **[Unsure]** *(copied merchants share stock)*
- Crafting specific equipment. **[Plausible]** *(was Unsure: a script can now add an item to the inventory, tested; the crafting screen would be our own)*
- NPC contracts that request particular materials. **[Plausible]**

The system should reward exploration without turning missions into repetitive resource-collection chores.

### 6.1 Currency roles

The proposed currency structure is:

| Currency | Intended purpose | Rating |
|---|---|---|
| Emeralds | General purchases, trading and NPC transactions | Plausible |
| Lapis | Applying specific enchantments | Plausible |
| Materials | Crafting and equipment upgrades | Plausible |
| Rubies | Character skills and instant Blacksmith upgrade completion | Unsure |
| Diamonds | Special weaponry and rare progression | Unsure |

The intention is to give each currency a distinct purpose.

### 6.2 Lapis and enchantments **[Plausible]**

> **Looked up:** items have enchant and gild functions, and their data holds the enchantment list. Choosing a specific enchantment in play is untried.

Lapis could replace the existing enchantment reroll system.

Instead of repeatedly rerolling equipment and hoping for a particular enchantment, players could spend a substantially higher amount of lapis to apply a specific enchantment.

This would make equipment progression more predictable and allow players to work toward specific builds.

The exact costs and restrictions remain undecided.

### 6.3 Rubies **[Unsure]**

Rubies would replace diamonds in the proposed skill and Blacksmith systems.

Rubies would have two primary uses:

- Purchasing character skills. **[Plausible]** *(with our own counter)*
- Instantly completing Blacksmith upgrades. **[Unsure]** *(an upgrade is tracked as a merchant quest; no function to finish one was found)*

The Blacksmith upgrade shortcut would cost exactly one ruby, regardless of the upgrade's current level or remaining requirements.

This does not replace the normal Blacksmith progression system. Players who do not want to spend rubies can continue using the existing upgrade process.

The intention is to preserve the Blacksmith's normal progression loop while providing an alternative for players who have a particular piece of equipment they want to finish immediately.

Diamonds would consequently remain available for other rare progression systems and special equipment.

## 7. Character Skill Tree **[Plausible]**

A relatively compact skill tree would provide additional character progression.

The early progression could focus on straightforward improvements, while later unlocks introduce more substantial effects and mechanics.

Potential categories:

- Health. **[Plausible]**
- Stamina capacity and regeneration. **[Possible]**
- Melee damage. **[Possible]** *(attack values have been changed)*
- Ranged damage. **[Possible]** *(set on the arrow, not the bow; done with a pak)*
- Movement speed. **[Possible, built]**
- Ammunition efficiency. **[Plausible]** *(was Unsure: as for ammunition conservation)*
- Healing. **[Plausible]**
- Environmental resistance. **[Possible]** *(our own system)*
- Elite damage. **[Unsure]**
- Artifact cooldowns. **[Plausible]**
- Character-wide enchantments. **[Possible]** *(was Unsure: see 7.1)*

### 7.1 Character-wide enchantments **[Possible]** *(was Unsure: tested in game three ways: a script applied the out-of-breath effect, a script applied a speed effect (+0.5), and a trial modifier gave the player Ricochet)*

Some later skill unlocks could provide enchantment-like effects directly to the character.

These would be separate from equipment enchantments.

The character-wide effects would need their own progression and data handling, then be incorporated into the player's effective capabilities.

Care must be taken to prevent unintended stacking when the same enchantment exists on both equipment and the character.

### 7.2 Skill tree philosophy

The skill tree should avoid becoming a large collection of mandatory incremental stat increases.

The goal is to create meaningful build decisions and unlock new interactions.

The design should avoid becoming what was jokingly described as **PathOfSpreadsheets**: dozens of small statistical improvements that players purchase simply because they are available.

## 8. Environmental Conditions **[Plausible]**

Maps could introduce temperature and environmental hazards.

Potential conditions:

| Condition | Effect | Rating |
|---|---|---|
| Extreme heat | Periodic damage | Plausible |
| Extreme cold | Reduced movement speed | Possible |
| Comfortable conditions | No penalty | Possible |

Players could mitigate environmental conditions through:

- Protective equipment. **[Possible]** *(worn gear can be read)*
- Consumables. **[Plausible]**
- Shelter. **[Plausible]** *(was Unsure: the engine can trace upwards for a roof, and our own maps can mark regions)*
- Alternative routes. **[Plausible]**

Environmental conditions could also interact with stamina:

- Heat increases stamina consumption. **[Possible]**
- Cold reduces stamina regeneration. **[Possible]**

These systems should be telegraphed and manageable. Environmental hazards should create interesting decisions rather than constant background annoyance.

## 9. Quests and Targeted Progression **[Plausible]**

> **Found:** an unused Quest Giver Room and its Retired Adventurer merchant are in the game files (`QuestGiver`, `RetiredAdventurer`). Camp has no door to it, but the devkit can teleport there. The merchant's own screen is reported not to work when modded in, so quests need to be connected up.
>
> **Looked up:** the game has its own quest system behind merchants (progress, count and objective quests, with saved state). Making new ones is untried.

A quest system would provide additional progression paths and rewards.

Potential quest categories:

- Exploration. **[Plausible]**
- Combat. **[Plausible]**
- Resource collection. **[Plausible]**
- Weapon-family challenges. **[Plausible]** *(the held weapon can be read)*
- Boss hunting. **[Plausible]**
- NPC contracts. **[Plausible]** *(the save already counts mob kills and progress)*

Potential rewards:

- Specific weapons. **[Possible]** *(a script put a copy of an item in the inventory in game; a chosen item from nothing is untried)*
- Rare materials. **[Plausible]** *(our own count)*
- Common materials. **[Plausible]**
- Emeralds. **[Possible]** *(was Unsure: a script added emeralds in game)*
- Other progression resources. **[Plausible]**

The primary purpose is to give players a way to work toward specific equipment and resources without completely eliminating random equipment drops.

NPC contracts could also provide repeatable objectives and create ongoing demand for materials.

## 10. Season Pass **[Unsure]**

*(was Unlikely. Changing Mojang's real season pass is still **Unlikely**; a reward track of our own, with our own counters and rewards, is **Plausible**.)*

The overhaul could customize the rewards available through the free season pass or potentially implement its own reward track.

Possible rewards include:

- Custom weapons.
- Armor.
- Rare and common materials.
- Emeralds.
- Lapis.
- Rubies.
- Consumables.
- Cosmetics.
- Special modification materials.

A significant technical question is how much of the existing season-pass system is server-authoritative. **[Unsure]** *(no claim function was found by name in the game's code; progress probably comes from Mojang's online service)*

Ideally, progression, eligibility, claim validation and reward grants should be controlled by the authoritative system rather than relying on client-side state.

The client would still need to display reward definitions and progression information. **[Plausible]** *(as our own reward track)*

## 11. Daily Trials Overhaul **[Plausible]**

Daily Trials should become a more substantial repeatable challenge system.

Potential improvements:

- More consequential mission modifiers. **[Possible]** *(tested: a trial lent to Creeper Woods gave 1.5 times speed, a player-wide Ricochet and 50% Freezing mobs)*
- Better combinations of enemy types and abilities.
- Higher difficulty tiers.
- More specialized challenges.
- Improved and expanded rewards. **[Possible]** *(tested: the reward was changed to a unique melee weapon and a Diamond Sword came out)*
- Additional reasons to experiment with different equipment.

Challenge categories could include: **[Plausible]** *(as our own local challenges)*

- Melee-focused challenges.
- Ranged-focused challenges.
- Limited healing.
- Environmental hazards.
- Elite hunting.
- Other equipment or combat restrictions.

Rewards could include materials, emeralds, lapis, rubies, rare crafting components and exclusive equipment.

The reward structure should encourage experimentation instead of reinforcing the same dominant builds.

## 12. New Endgame Content

The original game's endgame needs substantially more content and progression.

Three related concepts are being considered.

### 12.1 Gated endgame unlock **[Plausible]**

A new mode could unlock after completing a significant progression requirement.

Potential unlock conditions:

- Completing the campaign at Apocalypse +10.
- Reaching character level 150.

The preferred direction is to make the unlock represent an actual gameplay accomplishment rather than relying exclusively on character level.

Level 150 could potentially serve as an alternate unlock condition.

### 12.2 Endless Mode **[Plausible]**

> **Looked up:** the game already has endless-style content, and its settings are plain files. `thetower.configuration.json` lists the Tower's floors one by one: the floor's map piece, what kinds of reward it gives (any, melee, ranged, artifact), its challenge, and a difficulty change (a boss floor lowers it). There are Tower merchants (Blacksmith, Gilder, Artisan) and floor-complete rewards. `EndlessRampart.json` is another endless level. A table named EndlessStruggle is, probably, not the Tower's but the game's own scaling for the Apocalypse-plus levels (the difficulty code counts "endless struggles" per difficulty). Its 18 rows are read: each has a minimum, a maximum, the level it starts at (999 means never used) and a curve. Mob health and damage go 1.1 to 1.5 from level 5, mob speed 1.1 to 1.85, enchanted-mob chance 3 to 4.25 times, mob stagger resistance 1.5 to 10 times, healing you receive 0.95 down to 0.7 from level 10. Mob count, XP, shop prices, loot power, deflect and resurrection chance are all switched off. A .pak can replace files, so changing these numbers is likely possible, but it has not been tried. The Tower itself is mission 154 ("thetower"); it appears to take its floors from an online configuration with an expiry date, which would explain why it can't be started now. Starting it by script is untried.

An endless mode would provide a repeatable challenge for players who have completed the campaign.

Potential structure:

1. Enter an arena or dungeon.
2. Clear increasingly difficult encounters.
3. Periodically fight elite groups, minibosses or bosses.
4. Receive limited opportunities to recover or adjust equipment.
5. Continue until defeated or the player chooses to leave.

Difficulty could increase through:

- More dangerous enemy compositions.
- Increasing numbers of elite enemies.
- Additional enemy abilities and combinations.
- Environmental hazards.
- Periodic boss encounters.

Rewards would scale with progress, with special rewards at particular milestones.

The objective is to test builds and provide a long-term challenge, not simply increase enemy health indefinitely.

### 12.3 A new dimension **[Unsure]**

A more ambitious idea is to introduce an entirely separate dimension as a major endgame environment.

Rather than selecting another mission from the map, the player could be physically pulled out of the current world and transported somewhere unfamiliar.

The transition itself could be part of the experience.

Potential direction:

- An unusual event occurs during a mission. **[Plausible]**
- The environment begins behaving incorrectly. **[Unsure]**
- Something forcibly removes the player from the current dimension. **[Unsure]** *(the game has a function for travelling to a mission; calling it from a script, or from inside a mission, is untried)*
- The player arrives somewhere completely unfamiliar.
- The objective becomes surviving, exploring and potentially finding a way back.

Possible environmental concepts include:

**The Void**
- Unstable terrain. **[Plausible]** *(in predetermined pieces)*
- Unusual gravity. **[Plausible]** *(jump height is already changed)*
- Floating islands. **[Plausible]** *(block editing)*
- Areas that shift or disappear. **[Plausible]** *(in predetermined pieces)*
- Rare materials unavailable elsewhere. **[Plausible]**

**The Inverted World**
- Familiar environments distorted into hostile versions. **[Plausible]** *(the editor)*
- Existing enemies with altered abilities. **[Plausible]** *(was Unsure: trial definitions enchant and speed up mobs, and a script has applied an effect to the player)*
- Unique equipment modifications. **[Unsure]**
- Exploration and environmental puzzles. **[Plausible]** *(was Unsure: levels already script click objectives, triggers and gates, and our maps load)*

**The Beyond**
- Unfamiliar architecture. **[Possible]** *(an old custom level loaded on today's version)*
- New enemy factions. **[Unsure]** *(paks can replace or add models; rigging and animation are the hard part)*
- Unique bosses. **[Unsure]** *(as above)*
- Progressively deeper regions with increasing danger. **[Plausible]**

These are thematic possibilities rather than finalized settings.

The dimension could have its own progression, enemies, resources, equipment and environmental mechanics.

Endless Mode could potentially exist as an activity within this dimension.

### 12.4 Endgame structure

The three systems could serve different purposes:

| System | Primary purpose | Rating |
|---|---|---|
| Daily Trials | Repeatable challenges and targeted rewards | Plausible |
| Endless Mode | Long-term difficulty and build testing | Plausible |
| New Dimension | New exploration, enemies, equipment and progression | Unsure |

The new dimension is currently the most ambitious concept and could serve as the major endgame expansion.

Apocalypse +10 would be an unlock requirement, not necessarily the ultimate difficulty ceiling of the overhaul.


### 12.5 True End Finale: The Ender Dragon Encounter **[Unsure]**

To give the Echoing Void arc a definitive endgame conclusion, the Vengeful Heart of Ender encounter could serve as a narrative fake-out that transitions directly into a multi-stage boss fight against the Ender Dragon.
In this framing, the Ender Dragon is established as the true architect behind the Orb of Dominance, aligning with the original game's "Free the End" theme and recontextualizing the Heart of Ender as a subordinate manifestation of its power.
The encounter would unfold across three escalating phases:

Phase 1: Siege and Aerial Bombardment

The initial phase focuses on dismantling the dragon's environmental defenses while managing wide-area aerial suppression.
• End Pillar destruction: Players must destroy the surrounding End Pillars to make the dragon vulnerable, giving melee-focused builds clear ground objectives while ranged builds apply pressure. **[Unsure]**
• Carpet-bombing runs: Rather than firing isolated projectiles, the dragon executes sweeping passes across the arena, dropping multi-projectile rows of fireballs that force continuous movement. **[Unsure]** *(a dragon model would need adding)*

Phase 2: Arena Destruction and Void Fire

Once the pillars are destroyed, the encounter shifts toward dynamic terrain loss and aggressive area denial.
• Procedural\* terrain destruction: The dragon physically obliterates sections of the End island where players are standing, progressively shrinking the playable space. **[Plausible]** *(\*in predetermined pieces, which the game already does)*
• Void Fire strafing: The dragon performs low-altitude passes while breathing Void Fire, a high-damage hazard that restricts safe positioning across the remaining terrain. **[Unsure]** *(needs the dragon)*

Phase 3: The Orb of Absolute Power

At the start of the final phase, the dragon emits a roar and pulls the shattered fragments of the defeated Heart of Ender together into the Orb of Absolute Power, embedding it directly into its chest.
This phase introduces high-intensity bullet-hell patterns alongside spatial and temporal mechanics:
• Physical clones: The Orb generates solid, active copies of the dragon that move and attack independently rather than vanishing on contact like Illusioner decoys. **[Unsure]** *(the Illusioner already makes copies we might edit)*
• Z-axis and aerial threats: Attacks utilize verticality and mid-air spaces rather than remaining confined to the ground plane. **[Plausible]** *(the Chillager already attacks from above)*
• Void Bursts and temporal rewind: The dragon fires localized, high-energy Void Bursts at positions players previously occupied, then rewinds the arena state—snapping players back into mid-air over destroyed terrain and requiring rapid Elytra deployment to recover. **[Unsure]** *(Elytra exists; putting the arena back is the harder half)*
• Recursive shard depletion: Rather than relying on a single oversized health pool, the dragon's health bar is divided into sub-stages. Depleting a sub-stage ejects one of the Orb's constituent shards completely drained of its elemental power, permanently stripping away a portion of the dragon's maximum health and escalating the encounter's intensity. **[Unsure]**

---

## 13. Modding and Development Toolkit **[Possible, built]**

Beyond the gameplay overhaul, there is a longer-term ambition to create a community Minecraft Dungeons development kit.

The intention is to make it possible for other people to create and distribute their own modifications, including potentially continuing development if the original project is abandoned.

Potential toolkit components:

### Map editing
- Proper map editing functionality. **[Possible, built]** *(Dungeons Designer)*
- Support for creating entirely new maps. **[Possible, built]** *(a map made from nothing was played through, with its rewards)*
- Tools that allow other developers to contribute new environments. **[Possible]**

### Custom Realms tab **[Possible]** *(was Plausible: a test button on the mission map was added and clicked; no page or map list yet)*

A fourth tab on the mission map, **Custom Realms**, where installed mods add their own pages or entries: custom maps first, other content later. Each mod would describe itself (name, what it starts) and one shared script would draw the list, so mods do not each rebuild the map screen.

### Runtime modding
- Runtime extension through UE4SS and Lua where practical. **[Possible, built]**
- A more accessible alternative to relying entirely on opaque .pak workflows. **[Possible, built]**
- Support for adding and modifying game functionality. **[Possible, built]**

### Development support
- Game-specific autocomplete. **[Plausible]**
- Verified examples from Minecraft Dungeons scripts. **[Possible]**
- SDK dumps and reflection data. **[Plausible]** *(the dumps hold game data, so sharing needs care)*
- Confidence and provenance information for generated documentation. **[Plausible]**

### Mod distribution
- Standardized mod packaging. **[Possible, built]** *(zip install)*
- Dependency management. **[Plausible]**
- Loading and compatibility handling. **[Possible, built]** *(Mod Manager)*
- A consistent development workflow. **[Plausible]**

A runtime extension has already demonstrated the potential to add equipment slots to the game's existing six-slot system in under 200 lines of code. However, native registration and the final implementation remain unresolved.

The longer-term objective is to make the game's underlying systems accessible enough that other developers can build substantial content without having to independently reverse-engineer everything.

---

## 14. Technical Investigation and Implementation Considerations

> **Leads:**
> - [MCD Save Editor](https://github.com/CutFlame/MCDSaveEdit), MIT. It relies on DungeonTools, which is AGPL: learn the save format from it, but copy none of it into our MIT projects. Saves hold progress counters and mob kills.
> - [DungeonsLevelLoader](https://github.com/LukeFZ/DungeonsLevelLoader): loaded custom levels on older game versions. It shows no licence; its author gave permission on December 17, 2026. Some parts may come from flat20's work, which that permission may not cover. CCCode and Azuran have not given express permission for their work, so ask before using any of it.
> - Multiplayer idea: no server in charge. On joining, check both players run the mod, then send small messages such as "player one has this enchantment" for each side to apply.

The overhaul will require more than changing item statistics and configuration values.

Several systems may need direct modification or runtime extension.

Important areas to investigate:

- Procedural\* arena destruction and dynamic navigation-mesh updates during active boss encounters. **[Unsure]** *(\*predetermined pieces exist; updating where mobs can walk is the question)*
- State-history recording and entity-position rollback for temporal rewind mechanics. **[Unsure]**
- Multi-stage boss health-bar segmentation and sub-phase transitions. **[Plausible]** *(was Unsure: there is a boss health-bar component and health is an ordinary attribute)*
- Equipment registration and inventory structures. **[Unsure]**
- Equipment serialization and persistence. **[Unsure]** *(there is somewhere to store data; idea: give each item its own ID, hidden in a field the save keeps, since added item fields are dropped; each item's `power` is a near-unique decimal that survived saves, so it could serve)*
- Enchantment assignment and restrictions. **[Possible]** *(gilding by script worked, with crashes)*
- Player stat calculation and stacking. **[Plausible]**
- Damage reduction calculations. **[Plausible]**
- Stamina and movement behavior. **[Possible, built]**
- Ranged weapon and quiver interactions. **[Unsure]**
- Resource drops and NPC trading. **[Unsure]**
- Quest progression and reward handling. **[Plausible]**
- Season-pass progression and claim validation. **[Unlikely]**
- Multiplayer synchronization. **[Plausible]** *(was Unsure: see section 5)*
- Map creation and loading. **[Possible, built]** *(our own map loads without replacing a level file)*
- Mod loading and compatibility. **[Possible, built]**

The game's existing architecture should be investigated before committing to specific implementation approaches.

In particular, apparent capacity in an array or data structure does not necessarily mean that every system using it supports additional entries.

Technical feasibility, verified behavior and design intent should remain separate throughout development.

---

## 15. Overall Design Principles

The project currently follows several broad principles:

1. **Improve viability before resorting to nerfs.** Underperforming equipment should receive attention before dominant equipment is indiscriminately weakened.

2. **Mechanics over arbitrary statistics.** Difficulty should come from encounter design, enemy behavior and meaningful mechanics.

3. **Progression should offer player control.** Players should have ways to pursue specific equipment and upgrades rather than depending entirely on random drops.

4. **Currencies should have distinct purposes.** Avoid introducing resources that overlap unnecessarily.

5. **Preserve the game's accessibility.** Additional depth should not require an excessive amount of micromanagement.

6. **Avoid unnecessary complexity.** Systems should create decisions, not simply more numbers to manage.

7. **Preserve existing equipment identities.** Rebalancing should not erase what makes individual weapons interesting.

8. **Make endgame progression substantial.** Completing the original campaign should be the beginning of additional content, not the end of meaningful progression.

9. **Build toward community modding.** The longer-term toolkit should make the game's systems more accessible to other developers.

---

## 16. Outstanding Decisions

The following areas still require design decisions or technical investigation:

- Telegraphing clarity and reaction windows for temporal rewind and mid-air Elytra recovery.
- Whether ejected, power-drained Orb shards act solely as max-HP thresholds or remain in the arena as physical obstacles.
- Exact weapon balance targets and the list of weapons requiring adjustments.
- Final ranged weapon roles and quiver mechanics.
- Stamina costs, regeneration and exhaustion behavior.
- Whether armor enchantment slots offer three or nine choices.
- How gilded enchantments interact with the new enchantment budget.
- The precise Protection damage-reduction calculation.
- Lapis costs and restrictions for deterministic enchantment application.
- Ruby availability and skill-tree costs.
- Diamond-based special equipment progression.
- Mining resource distribution and crafting recipes.
- Environmental hazard severity and mitigation.
- Quest structure and repeatable contracts.
- Season-pass implementation and authority.
- Daily Trial difficulty and reward structure.
- Endless Mode unlock conditions and scaling.
- The identity and structure of the new dimension.
- Technical requirements for expanding equipment slots and supporting new maps.

## 17. Adding New Enchantments **[Unsure]**

**Status:** Idea only. Adding new enchantments to the game has not been confirmed as possible.

- A Powerful or Ultimate look for it: **[Possible]** *(done for Acrobat)*
- Behaving as described, run by a script of our own: **[Plausible]**
- Changing Pain Cycle itself into it: **[Unsure]**
- A brand new entry the game saves and shows as its own: **[Unsure]** *(a script can now add a number to one of the game's lists, which worked for missions, but enchantment definitions appear to be compiled code, and giving a new mission number borrowed data crashed the game)*

### 17.1 Death Merchant / Merchant of Death

An upgraded version of **Pain Cycle**, as either a **Powerful** or an **Ultimate** enchantment.

| | Pain Cycle | Death Merchant | Rating |
|---|---|---|---|
| Health cost | Each attack drains health and grants one stack | Health drains slowly and constantly | Plausible |
| Damage | A quintuple-damage hit, released at 5 stacks | Triple damage | Plausible |
| Healing | None from the enchantment | Drains the health of mobs around you, offsetting your own drain | Plausible |

The idea in one line: **stay in the fight to stay alive.**

Still undecided:

- The name: Death Merchant or Merchant of Death.
- Powerful or Ultimate.
- How fast your health drains, how much is taken from mobs, and how far the drain reaches.
- What happens between fights, and whether the drain can kill you.
- Whether the triple damage applies to all damage or only melee.

---

## 18. Findings So Far

What has been learned about the game, as of December 17, 2026. The technical detail (names, addresses, code) is in `Scripting Feasibility.md`.

**Tested** means seen working in the game. **Built** means written but not confirmed there. Everything is single player on the Steam version unless noted.

### 18.1 Running mods

- **Tested:** UE4SS works with this game, but only if it is loaded after the game has started. The Mod Manager does that on Launch.
- **Tested:** loading it also needs a few fixes to the running game, so going between camp and missions doesn't crash. They are made for this one version of the game. The crash on quitting has not been seen since.
- **Open:** why loading at startup crashes, and why mods sometimes don't load.
- **Tested:** pak mods change data and art. Scripts can also reach things paks can't, such as enchantments.

### 18.2 Stamina and movement (§4)

- **Tested:** stamina with sprinting and rolling, shown on the roll button. Rolls cost 30 of 100, sprinting 15 a second, refill 10 a second. Running dry exhausts you until 30.
- **Tested:** WASD movement, and attacking without walking. The last fix for click-to-walk taking over in combat is not confirmed.
- **Built:** jumping on Space for 20 stamina. The jump itself was tested on another key.
- **Tested:** Acrobat lowers stamina costs, Multi-Roll (now called Quick Recovery) refills faster, and armor with a longer roll cooldown doubles the roll cost.
- **Tested:** slow melee weapons make you 10% slower and quick ones 5% faster.
- **Tested:** effects that trigger on a roll still work.

### 18.3 Enchantments (§5, §17)

- **Tested:** their numbers can be changed. Thundering and Radiance were made to trigger on every hit.
- **Tested:** the level III limit can be raised to V. About 100 enchantments show new numbers at IV and V by themselves; only Chains V was tried in combat.
- **Tested:** an enchantment can be made Common or Powerful and priced higher. **Ultimate** is our own look on a Powerful one, with blue art and video.
- **Tested:** a script can gild an item, once per item. Crashes happened during testing.
- **Tested:** names, descriptions and icons can be changed with a pak (English only).
- **Not tried:** a brand new enchantment.

### 18.4 Weapons and combat (§2, §3)

- **Tested:** melee damage and range can be changed while playing.
- **Found:** ranged damage is set on the arrow, not the bow.
- **Tested:** the game can be asked for a weapon's attack speed.
- **Tested:** damage taken can be changed, but must be held, because the game writes it back.
- **Tested:** we can spawn enemies and they behave normally.

### 18.5 Saves and persistence (§5, §14)

- **Tested:** a save can be opened, changed and closed again with the game shut, using our own copy of MCD Save Editor.
- **Tested:** the game drops fields it does not know, including new ones on items. It rewrites the whole save.
- **Tested:** a mod can add yes/no "progression keys" while you play. They survive, but can't be removed or listed.
- **Tested:** the hidden character **name** field is our best storage. A mod wrote 16.7 million characters and read them back after a restart. It can be changed and cleared.
- **Idea:** tell items apart by their `power` number, which is nearly unique.
- **Not tried:** how any of this behaves in multiplayer or with cloud saves. Back up saves before testing.

### 18.6 Armor slots (§5)

- **Tested:** extra Helmet and Boots boxes can be added, and health and life steal from armor in them applied.
- **Found:** power level did not count the extra armor.
- **Built, never run:** registering the slots properly with the game.
- Saving what is in them now has a possible home (18.5).

### 18.7 Maps and the editor (§12, §13)

- **Tested:** Dungeons Designer edits the camp (blocks, shops, pieces from other maps) and missions (mobs and arena waves).
- **Tested:** the game follows a map section order we choose. The map-wide sea has to be moved to match.
- **Tested:** pieces can only face one way per piece type, and a copied merchant shares the original's stock.
- **Found:** the old custom map table (LukeFZ's loader) starts a level with a game console command. Whether today's game still has it is untried.
- **Found:** an [old community post](https://www.reddit.com/r/MinecraftDungeons/comments/j9l3gy/minecraft_dungeons_custom_levelsmodding_update/) reports custom clickable objects with their own menus, turrets and cutscenes. Not tried on today's version.
- **Tested:** our own map, made from nothing in the Designer, loads with its own level file while a real mission keeps its number: the mission's cinematic, spoken ending and reward chest all played, and the objective text and exit marker show. The game's level file is left alone.
- **Tested:** custom end rewards and modifiers. A daily trial's definition lent to Creeper Woods showed its modifiers on the map and applied them (1.5 times speed, player Ricochet, 50% of mobs Freezing), and the reward became a unique Diamond Sword.
- **Tested:** own name, story and loading picture (a pak): the mission map and loading screen showed them. The Designer's dialog for it was built after, and is checked outside the game only.
- **Open:** more than one own map at a time, custom maps in multiplayer, and fights on our own maps.

### 18.8 Camp, quests and currencies (§6, §9)

- **Found:** an unused Quest Giver Room and merchant are in the files.
- **Found:** the game has a wallet for currencies, holding emeralds and gold. Adding a new one is untried.
- **Likely:** a truly new kind of merchant needs new game code.
- **Tested:** a script added 100 emeralds, and put a copy of an item you carry in the inventory (common, no enchantments).
- **Tested:** a game effect can be put on the player and read back (Sweet Berry Swiftness: speed x 1.15 to 1.65). **Warning:** three similar effects (Swiftness Potion, Swiftfooted, Boots of Swiftness), put on bare, dropped speed by 1.0 instead (x 0.15), and were taken off again at once.
- **Tested:** the stash's equipment map can be read: 0 to 2 are the three hotbar slots, 3 melee, 4 ranged, 5 armor.

### 18.9 Still unsolved

- Emeralds flying off from pots. The old pak fix does not stop it.
- Multiplayer, for everything above.
- Keeping the mods from ever uploading to cloud saves. An idea exists (hide that screen), untested.

### 18.10 Looked up in the game's code

Found by name in the game's classes and functions on December 17, 2026. **Found** is not the same as working: none of this was run.

- **Stats and effects:** the game uses Unreal's ability system. Health, shields, damage taken (all, melee, ranged, fall), healing, melee damage, speed, angle, range and life steal, artifact damage and cooldown, potion cooldown and souls are attributes. Enchantments and buffs are effect classes. A script has already applied one (the out-of-breath effect, 18.2).
- **Trials:** a definition holds rewards (rarity, item type, weight) and modifiers (player damage, health and speed, mob speed, mob and player enchantments, extra emeralds, lives, swapped mob types).
- **Quests:** merchant quest classes with saved progress.
- **Money:** a wallet with add, balance and deduct, holding emeralds and gold.
- **Items:** functions to add an item to the stash, enchant, gild and salvage.
- **Ammunition:** separate classes for arrow types and quivers (burning, poison, void, fireworks, harpoon and more).
- **Endless content:** the Tower (floor list in `data/lovika/configs/thetower.configuration.json`, its own merchants and rewards), `EndlessRampart.json`, and an EndlessStruggle scaling table with about twenty multipliers.
- **Messages between players:** a chat message can be sent to the host.
- **Enemy AI:** appears to be compiled code. No behaviour-tree files were found.
- **Ender Dragon:** no model or class for one was found. The Elytra model is there.
- **Read in game:** the enchantment finder holds one path, the folder `Components/Enchantments/`, so the game appears to scan that folder for enchantments. A pak that adds a file there might be picked up; untried.

---

## Conclusion

The overhaul is intended to address the original game's limitations as a connected set of systems rather than a collection of isolated balance changes.

Weapon viability, ranged combat, armor specialization, enchantments, stamina, mining, currencies, quests and environmental conditions should reinforce one another.

The progression systems should give players greater control over their builds, while the difficulty and endgame systems provide reasons to keep developing those builds.

The longer-term ambition extends beyond the overhaul itself: a community development toolkit that makes Minecraft Dungeons substantially more accessible to modders and content creators.