# Minecraft Dungeons 1 — Overhaul Project

**Project design report**  
**Last updated:** December 23, 2026  
**Status:** Concept development and technical investigation. The movement system and the modding tools are released (4, 13)  

**Ratings added:** December 17, 2026, from what has been built and looked into so far. They are judgements, not guarantees.

**Re-rated:** December 17, 2026, after looking up the game's classes and functions (18.10). A move to Plausible means the game appears to have what is needed; nothing moved that way has been tried.

**Whole document reviewed:** December 22, 2026, against our test results, the released mods and the game's files. Nothing new was run in game for it. Choices made that day are marked **Decided**.

**Re-rated:** December 22, 2026, after making a JMAP dump and reading some of the game's own code. Most of what moved to Plausible that day has not been tried in game; lines that were say **Tested**.

**Whole document re-reviewed:** December 23, 2026, after doing ~63 separate ideas being tested, nearly all 63 came out as positive for our ideas and findings. **Tested**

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
| Utility bows | Marking, debuffs and other support effects | Plausible |

Two existing weapons illustrate the balance problem:

**Imploding Crossbow**

Its strength comes from combining crowd control, enemy grouping and area damage. It pulls enemies together and then delivers substantial explosion damage to everything caught in the effect.

The intention is to preserve its identity as a crowd-control weapon while reducing its ability to also eliminate entire groups effortlessly. **[Plausible]**

**Elite Power Bow**

Its strength comes from extremely high direct damage. Its identity should remain that of a powerful precision weapon, but with meaningful tradeoffs such as slower firing, weaker sustained damage output and limited area coverage. **[Plausible]**

> **Looked up:** its charge time, charged damage and rate of fire are plain weapon settings (18.11). Section 23.1 offers a second way to play it.

### 2.3 Ranged armor and enchantments **[Plausible]**

Ranged combat should receive dedicated equipment support without making every ranged build dependent on a particular weapon.

Potential effects include:

- Faster draw speed. **[Possible]** *(was Plausible. Tested December 22: a script cut a bow's charge time from 0.12 to 0.03 seconds while playing, and it was not among the things that failed)*
- Improved ammunition conservation. **[Plausible]** *(was Unsure: the game already has effects that add arrows and bundle size)*
- Precision and marking bonuses. **[Plausible]** *(was Unsure: the game seems to have a mark of its own, used by the Hunting Bow; a script could also keep its own list of marked mobs)*
- Quickdraw effects after dodging. **[Plausible]** *(the mod already sees rolls)*
- Improved quiver effectiveness. **[Plausible]** *(was Unsure: quivers are item classes of their own, and arrow damage has been changed)*
- Bonus damage against isolated or marked targets. **[Plausible]** *(was Unsure: characters have a "damage taken" multiplier, with a separate one for ranged damage, so a script could raise it on a marked mob. In co-op that would probably help everyone. Tested December 22: a zombie marked by a script took the extra damage)*
- Suppression and debuff effects. **[Plausible]** *(was Unsure: ranged enchantments that freeze and poison already exist, and enchantment numbers have been changed. Tested December 22: a script froze one zombie solid. Its speed went to 0, and was normal again about 8 seconds later)*

Ranged equipment should also provide utility to melee builds. For example, a player could mark or weaken an enemy with a bow before engaging it in melee.

### 2.4 Quiver system **[Plausible]**

Quivers are an important part of the ranged overhaul.

Different ammunition types could provide specialized effects, including elemental damage, control effects, debuffs and other utility. **[Plausible]** *(was Unsure: the weapon's own attack settings name the arrow it shoots, which a script should be able to change, and poison, burning, void and firework arrows already exist. A new type would be one of those, changed. Tested December 22: a script made the held weapon shoot firework arrows, normal and charged, and it was not among the things that failed)*

Different weapon categories could also interact with quiver ammunition differently, particularly regarding consumption rates. **[Plausible]** *(consumption rates)*

The objective is to make quivers a meaningful part of ranged build construction rather than an afterthought.

## 3. Difficulty Rebalance **[Plausible]**

The overall game is considered too easy, particularly when using dominant weapon and enchantment combinations.

The solution should not simply be to increase enemy health, damage or population.

Potential difficulty improvements include:

- More intelligent enemy behavior. **[Unlikely]** *(AI is built into the game: its decision tree is part of the compiled code, and no behaviour-tree files were found, so there is probably nothing of that kind to edit)*
- Better enemy compositions. **[Possible]** *(spawned mobs keep their AI, and Dungeons Designer changes a mission's mobs and arena waves, both seen in game)*
- Flanking and coordinated attacks. **[Unsure]** *(was Unlikely: a script can reach each mob's controller, which has functions to walk to a spot, stop, and face something; the mob's own AI may simply override them. Tested December 22: it does. A walking zombie sent away moved a little, still facing the player, then came back, and one in mid-attack ignored the order. With its thinking stopped first it did walk there, see 18.4)*
- More dangerous combinations of support and elite enemies. **[Possible]**
- Increased enemy durability where appropriate. **[Plausible]**
- More meaningful encounter mechanics. **[Plausible]**
- Additional environmental threats. **[Plausible]** *(death zones work on our own maps)*

Enemy difficulty should come from how encounters function, not exclusively from inflated statistics.

The Deflect enchantment should not become a blunt solution to excessive ranged damage. Ranged combat needs to be balanced through its own systems.

## 4. Movement and Stamina **[Possible, built and released]**

The existing rolling system could be replaced with a stamina-based movement system.

> **Released:** this is the Movement Mod, version 1.0. 100 stamina; a roll costs 30, a jump 20, sprinting 15 a second. It refills at 10 a second after a one-second rest. Running dry exhausts you until 30. It also adds jumping and WASD movement. How it behaves in co-op has not been properly tested.

Proposed mechanics:

- Sprinting becomes available. **[Possible, built]**
- Players can perform multiple consecutive rolls. **[Possible, built]**
- Sprinting continuously consumes stamina. **[Possible, built]**
- Rolling consumes a larger amount of stamina immediately. **[Possible, built]**
- Repeated rolls become increasingly costly. **[Possible]** *(not built yet)*
- Exhaustion temporarily prevents sprinting and rolling. **[Possible, built]**
- Normal walking and combat remain available during exhaustion. **[Possible, built]** *(walking is slower while exhausted)*

Stamina should create movement decisions without making ordinary movement unnecessarily restrictive.

It could also interact with environmental conditions:

- Heat increases stamina consumption. **[Possible]**
- Cold reduces stamina regeneration. **[Possible]**
- Equipment and character progression can improve stamina management. **[Possible, built]** *(Acrobat, Quick Recovery, weapon weight)*

The released costs and exhaustion behavior are a first version, and can still be tuned.

## 5. Armor Equipment Slots **[Unsure]**

> **Looked up:** equipment sits in a map on the stash, from slot name to slot. The inventory screen goes through that map when it is set up, and which slot an item takes is decided by game code (`GetSlotTypeForItemType`), as is the saving. So a real new slot probably needs the game's own code to accept it. Our own boxes with our own storage, as the earlier test did, stays the likelier route. The slot map has since been read in game (18.8).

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

There is an indication that the game's underlying arrays may permit additional equipment slots, potentially up to approximately 255 entries. This is not yet a verified implementation capability. **[Unsure]** *(the 255 figure: it is probably just the highest number that kind of list can count to. The character, and the saved copy of it, are each built with six gear slots: three artifacts, melee, ranged and armor)*

The actual work may involve:

- Equipment enumeration and registration. **[Possible]** *(was Plausible. Tested December 22: a script added a slot and the game counted it, 20 slots became 21, then 20 again once removed. Nothing has been worn in it yet, it would still need saving by us, and the inventory is the next question)*
- Inventory handling. **[Unsure]**
- Serialization and persistence. **[Possible]** *(tested in single player: a mod added keys to the character's progression keys while the game ran, they were saved, and it read them back after a restart; added fields are dropped, and no way to list keys has been found; the character's name held 16.7 million characters that a mod wrote and read back after a restart, which gives editable storage; a store that uses it, with a backup file beside it, is built but not yet tested in game)*
- Equipment UI. **[Plausible]** *(a test added the boxes)*
- Drop generation. **[Possible]** *(was Plausible. Tested December 22: a script dropped Boots of Swiftness on the ground in a mission. Paks have changed amounts)*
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
- Selling resources for emeralds. **[Possible]** *(was Unsure: a script added 100 emeralds to the wallet in game. A script also dropped emeralds on the ground on December 22, and that was not among the things that failed)*
- Trading with NPCs. **[Unsure]** *(copied merchants share stock)*
- Crafting specific equipment. **[Possible]** *(was Plausible: a script gave a chosen weapon at a chosen power, tested. It came out common with no enchantments, though more was asked for. The crafting screen would be our own)*
- NPC contracts that request particular materials. **[Plausible]**

The system should reward exploration without turning missions into repetitive resource-collection chores.

### 6.1 Currency roles

The proposed currency structure is:

| Currency | Intended purpose | Rating |
|---|---|---|
| Emeralds | General purchases, trading and NPC transactions | Plausible |
| Lapis | Applying specific enchantments | Plausible |
| Materials | Crafting and equipment upgrades | Plausible |
| Rubies | Character skills and instant Blacksmith upgrade completion | Plausible, with our own counter |
| Diamonds | Special weaponry, weapon reconfiguration (23) and rare progression | Plausible, with our own counter |

The intention is to give each currency a distinct purpose.

> **Decided (December 22):**
>
> - Rubies are the rarest. Diamonds are more common than rubies, but not common at all.
> - Lapis will likely be needed a lot. Its deposits are not frequent, but each gives several pieces, like redstone.
> - Charged Redstone Cores (22) are a crafting material like the others, not a currency.
>
> **Tested:** the game's own wallet does not accept a new currency. Adding rubies to it did nothing in one test and crashed the game in another. Rubies and diamonds need a counter of our own, and there is a place to save one (18.5).
>
> **Beam colors (added December 22):** diamonds and rubies lying on the ground get a beam of their own color. **[Plausible]**
>
> | Drop | Suggested color | Red, green, blue | Already used nearby |
> |---|---|---|---|
> | Diamonds | Light cyan | 90, 240, 255 | Artifacts are a deep blue (0, 5, 255 or 0, 77, 255) |
> | Rubies | Pinkish red | 255, 20, 90 | Food is pure red (255, 0, 0) |
>
> The colors are only suggestions, picked so they don't get mixed up with what the game already uses. Others in use: gold is yellow, emeralds green, arrows and TNT orange, rare items green, unique items orange, common items whitish gray.
>
> **Looked up:** an item's own color is a setting in the blueprint of its on-the-ground version, and it beats the rarity color. Seen in game on the Boots of Swiftness. Setting one on an item of ours is untried.

### 6.2 Lapis and enchantments **[Plausible]**

> **Looked up:** items have enchant and gild functions, and their data holds the enchantment list. Choosing a specific enchantment in play is untried.

Lapis could replace the existing enchantment reroll system.

Instead of repeatedly rerolling equipment and hoping for a particular enchantment, players could spend a substantially higher amount of lapis to apply a specific enchantment.

This would make equipment progression more predictable and allow players to work toward specific builds.

The exact costs and restrictions remain undecided.

### 6.3 Rubies **[Plausible]** *(was Unsure: with a counter of our own. Finishing an upgrade instantly is tested, see below)*

Rubies would replace diamonds in the proposed skill and Blacksmith systems.

Rubies would have two primary uses:

- Purchasing character skills. **[Plausible]** *(with our own counter)*
- Instantly completing Blacksmith upgrades. **[Possible]** *(was Plausible, and Unsure before that: in the game's code, an upgrade counts as finished when it has no quest attached, and a script should be able to remove that quest. Tested December 22: with the quest removed, the item left the slot a few seconds later. The Blacksmith raises an item to your power level, so what counts is whether its power went up. Tested again the same day, measured: Boots of Swiftness went in at power 24 and came back at 33, seconds later and with no missions played. So it works)*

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
- Elite damage. **[Plausible]** *(was Unsure: a script could raise the "damage taken" multiplier of elite mobs; the game can say which mobs are raid captains and which enchantments a mob has)*
- Artifact cooldowns. **[Possible]** *(was Plausible. Tested December 22: a script made cooldowns five times shorter, and readied all artifacts at once; neither was among the things that failed)*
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
- Shelter. **[Possible]** *(was Plausible. Tested December 22: a script looked straight up and could tell open sky from something overhead. Our own maps can also mark regions)*
- Alternative routes. **[Plausible]**

> **Found (December 23):** the potion is its own item slot, as you thought: one built-in slot of the type "health potion", beside melee, ranged, armor and the three artifacts. By the look of its code, the slot takes any item without checking the kind. The game already has eight other potions built the same way (Strength Potion, Swiftness Potion, Oakwood Brew, Shadow Brew, Burning Brew, Sweet Brew, Dense Brew and Potion of Water Breathing). Those are the ones that drop on the ground during a mission; they have no slot of their own. The save has no place for the potion slot, so a mod has to remember the choice itself.
>
> **Tested (December 24):** the slot accepted all eight of the game's other potions (Strength, Swiftness, Shadow Brew, Burning Brew, Oakwood Brew, Sweet Brew, Dense Brew, Water Breathing). The button shows the new potion by itself, and drinking it works. The game gives these potions no cooldown in the slot, so the test page starts one itself, as long as the health potion's (45 seconds). A brew of our own, your Berserker Brew, changed melee and ranged damage for 30 seconds and ended by itself. Its bonuses add up with your gear's: melee went from 130% to 180%, ranged from 120% to 45%.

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
- NPC contracts. **[Plausible]** *(the save already counts mob kills and progress. Tested December 22: a script can read the game's kill count for a mob by its name. The names are the save's own: ordinary zombies are `zombievariant0`. The count rises at once, during the mission)*

Potential rewards:

- Specific weapons. **[Possible]** *(a script gave a chosen weapon at a chosen power in game; it came out common, with no enchantments)*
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

A significant technical question is how much of the existing season-pass system is server-authoritative. **[Unsure]** *(there is a claim step in the game, but the season's data comes from an online service, and "no connection" is one of the reasons it can be unavailable)*

Ideally, progression, eligibility, claim validation and reward grants should be controlled by the authoritative system rather than relying on client-side state.

The client would still need to display reward definitions and progression information. **[Plausible]** *(as our own reward track)*

## 11. Daily Trials Overhaul **[Plausible]**

Daily Trials should become a more substantial repeatable challenge system.

> **Tested since:** lending a trial works on one of the game's real missions. Doing it to a mission number of our own crashed the game, and Dungeons Designer's own reward and modifier settings did nothing, so they were left out of version 0.1. Trials on our own maps need another way.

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

> **Decided (December 22):** Endless Mode and Deep Mining (20) are two takes on the same idea. The Beyond is something else. It can only be reached after the unlock in 12.1, which also opens other ideas such as Endless Mode.

### 12.1 Gated endgame unlock **[Plausible]**

A new mode could unlock after completing a significant progression requirement.

Potential unlock conditions:

- Completing the campaign at Apocalypse +10.
- Reaching character level 150.

The preferred direction is to make the unlock represent an actual gameplay accomplishment rather than relying exclusively on character level.

> **Decided (December 22), most likely:** beating the game at Apocalypse +10.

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
- The environment begins behaving incorrectly. **[Plausible]** *(was Unsure: one of our test maps loaded with no sun, no music and no ambience, which was very unsettling. The game has ambience zones, with separate settings for look and sound, that a script should be able to change. Tested December 22: a script turned the sunlight red and back, in two maps, and it was not among the things that failed. Checked in the files: every ambience zone in the game's own maps only changes the sound. The switch for the look is off. Turning it on with a script changed nothing that could be seen, so zones are not the way. Changing the light itself, like the red sun, is)*
- Something forcibly removes the player from the current dimension. **[Plausible]** *(was Unsure: starting one of our maps from the mission map works, and nothing found in the game's code stops it from inside a mission. Tested December 22: starting another mission from inside one works, see 14. Moving the player to another part of the same map also worked)*
- The player arrives somewhere completely unfamiliar.
- The objective becomes surviving, exploring and potentially finding a way back.

Possible environmental concepts include:

**The Void**
- Unstable terrain. **[Plausible]** *(in predetermined pieces)*
- Unusual gravity. **[Possible]** *(was Plausible. Tested December 22: a script set your gravity to 0.3 of normal, and it was not among the things that failed)*
- Floating islands. **[Plausible]** *(block editing)*
- Areas that shift or disappear. **[Plausible]** *(in predetermined pieces)*
- Rare materials unavailable elsewhere. **[Plausible]**

**The Inverted World**
- Familiar environments distorted into hostile versions. **[Plausible]** *(the editor)*
- Existing enemies with altered abilities. **[Plausible]** *(was Unsure: trial definitions enchant and speed up mobs, and a script has applied an effect to the player)*
- Unique equipment modifications. **[Unsure]**
- Exploration and environmental puzzles. **[Plausible]** *(was Unsure: levels already script click objectives, triggers and gates, and our maps load)*

**The Beyond**
- Unfamiliar architecture. **[Possible, built]** *(maps made in Dungeons Designer load and play)*
- New enemy factions. **[Unsure]** *(paks can replace or add models; rigging and animation are the hard part)*
- Unique bosses. **[Unsure]** *(as above)*
- Progressively deeper regions with increasing danger. **[Plausible]**

These are thematic possibilities rather than finalized settings.

The dimension could have its own progression, enemies, resources, equipment and environmental mechanics.

Endless Mode could potentially exist as an activity within this dimension. *(Since decided: the two are separate, and the same unlock opens both.)*

### 12.4 Endgame structure

These systems could serve different purposes:

| System | Primary purpose | Rating |
|---|---|---|
| Daily Trials | Repeatable challenges and targeted rewards | Plausible |
| Endless Mode | Long-term difficulty and build testing | Plausible |
| Deep Mining (20) | The same idea as Endless Mode, built around resources and risk | Plausible |
| New Dimension | New exploration, enemies, equipment and progression | Unsure |

The new dimension is currently the most ambitious concept and could serve as the major endgame expansion.

Apocalypse +10 would be an unlock requirement, not necessarily the ultimate difficulty ceiling of the overhaul.


### 12.5 True End Finale: The Ender Dragon Encounter **[Unsure]**

To give the Echoing Void arc a definitive endgame conclusion, the Vengeful Heart of Ender encounter could serve as a narrative fake-out that transitions directly into a multi-stage boss fight against the Ender Dragon.
In this framing, the Ender Dragon is established as the true architect behind the Orb of Dominance, aligning with the original game's "Free the End" theme and recontextualizing the Heart of Ender as a subordinate manifestation of its power.
The encounter would unfold across three escalating phases:

Phase 1: Siege and Aerial Bombardment

The initial phase focuses on dismantling the dragon's environmental defenses while managing wide-area aerial suppression.
• End Pillar destruction: Players must destroy the surrounding End Pillars to make the dragon vulnerable, giving melee-focused builds clear ground objectives while ranged builds apply pressure. **[Plausible]** *(was Unsure: the game has an End Pillar object, with a charge that can be drained, waves of mobs, a boss setting and a defeated state. Tested December 22: it can be spawned and set to defeated, but it is not the obsidian kind meant here. No obsidian pillar or End crystal was found among the game's objects, so those would be ours: built from blocks, with a script for the crystal)*
• Carpet-bombing runs: Rather than firing isolated projectiles, the dragon executes sweeping passes across the arena, dropping multi-projectile rows of fireballs that force continuous movement. **[Unsure]** *(a dragon model would need adding. Tested December 22: a script can drop a row of the Ghast's fireballs, through the game's own launcher. One takes about 111 of the player's 239 health and leaves a fire. As they are, they spare mobs, whoever fires them, so the dragon's fireballs would not hurt its own side. With one setting on the ball turned off (`ignoreFriendlyFire`) they hurt mobs too, 107 damage to a zombie, so a player can use them as well. The Chillager's falling ice does work: it follows a target, drops and breaks)*

Phase 2: Arena Destruction and Void Fire

Once the pillars are destroyed, the encounter shifts toward dynamic terrain loss and aggressive area denial.
• Procedural\* terrain destruction: The dragon physically obliterates sections of the End island where players are standing, progressively shrinking the playable space. **[Plausible]** *(\*in predetermined pieces, which the game already does. Tested December 22: a script loaded an extra piece of map into a running mission and took it out again)*
• Void Fire strafing: The dragon performs low-altitude passes while breathing Void Fire, a high-damage hazard that restricts safe positioning across the remaining terrain. **[Unsure]** *(needs the dragon)*

Phase 3: The Orb of Absolute Power

At the start of the final phase, the dragon emits a roar and pulls the shattered fragments of the defeated Heart of Ender together into the Orb of Absolute Power, embedding it directly into its chest.
This phase introduces high-intensity bullet-hell patterns alongside spatial and temporal mechanics:
• Physical clones: The Orb generates solid, active copies of the dragon that move and attack independently rather than vanishing on contact like Illusioner decoys. **[Unsure]** *(the Illusioner already makes copies we might edit)*
• Z-axis and aerial threats: Attacks utilize verticality and mid-air spaces rather than remaining confined to the ground plane. **[Plausible]** *(the Chillager already attacks from above. Tested December 22: fireballs, arrows and the Chillager's ice can all be sent down from above by a script, and the player can be thrown into the air)*
• Void Bursts and temporal rewind: The dragon fires localized, high-energy Void Bursts at positions players previously occupied, then rewinds the arena state—snapping players back into mid-air over destroyed terrain and requiring rapid Elytra deployment to recover. **[Unsure]** *(Elytra exists; putting the arena back is the harder half. Found December 22: another boss's void projectile, `BP_PerfectFormVoidSlug_Final`, is fired three at a time by the launcher mentioned above)*
• Recursive shard depletion: Rather than relying on a single oversized health pool, the dragon's health bar is divided into sub-stages. Depleting a sub-stage ejects one of the Orb's constituent shards completely drained of its elemental power, permanently stripping away a portion of the dragon's maximum health and escalating the encounter's intensity. **[Unsure]**

### 12.6 Pseudo-procedural maps **[Plausible]**

*Idea logged December 23, 2026. Untried.*

Use one hand-built map with a fixed layout, and vary which routes are open each run by controlling the key carriers: the mobs that are killed to get the key for a locked gate. A gate whose key carrier is removed, or never spawned, stays locked, so that route is closed for the run.

Reference: the cave maze in Lumber Tycoon 2, where each play randomizes which pathways are open or blocked.

- Removing or not spawning chosen key carriers at level start (for example from `GameBP:OnLevelStarted`). **[Plausible]** *(scripts can spawn mobs and they behave normally; removing a specific placed one is untried)*
- Choosing which gates stay locked from a seed, so a run can be shared or replayed. **[Plausible]**
- Guaranteeing the start, objectives and exit stay reachable whatever the seed picks. **[Plausible]** *(our own logic; the main risk is a soft-lock with no key anywhere)*
- Moving objectives, chests and mob groups so they follow the open routes. **[Unsure]**
- Telling the player a gate is meant to stay locked this run (a visible cue), so it doesn't read as a bug. **[Unsure]**
- Multiplayer: every player must see the same locked gates. **[Unsure]**

Possible uses: Endless Mode floors (12.2), Daily Trials variants (§11), the Void and Inverted World arenas (12.3).

To decide: whether to remove carriers or never spawn them (not spawning is probably simpler and safer), and how many gates a map needs before runs feel different.

> **Tested (December 23):** gates with a key, and gates that a button or a fight opens, work in our own maps.
>
> **Looked up (December 23), not tried in our own maps:**
> - The game can already vary its routes without a script. In its own levels, 179 of 652 stretches pick one map piece out of several, often with a weight for each, and side paths can have a probability. So a map could have two or three versions of the same piece, one with the way open and one with it blocked.
> - That way, objectives, chests and mobs could be part of each version, so they would follow the open route.
> - In the game's level files a key belongs to a spot, not to a mob: each locked gate names the place where its key appears (93 times, always one place). With several places, the game most likely puts one key at a random one of them. A mob that drops the key would probably need a script.
> - The game makes each level from a seed, and has a console command to force one (`Dungeons.level.forcedseed`). That could be the way to share or replay a run. In multiplayer all players probably get the same seed, but that was not checked.

---

## 13. Modding and Development Toolkit **[Possible, built and released]**

Beyond the gameplay overhaul, there is a longer-term ambition to create a community Minecraft Dungeons development kit.

> **Released (December 2026):** Dungeons Designer 0.1, Dungeons Mod Manager 1.2 and Movement Mod 1.0, on NexusMods and GitHub.

The intention is to make it possible for other people to create and distribute their own modifications, including potentially continuing development if the original project is abandoned.

Potential toolkit components:

### Map editing
- Proper map editing functionality. **[Possible, built]** *(Dungeons Designer)*
- Support for creating entirely new maps. **[Possible, built]** *(a map made from nothing was played through, with its rewards; it can hold mobs, fights, checkpoints, death zones and an end point, but not chests yet)*
- Tools that allow other developers to contribute new environments. **[Possible]**

### Custom Realms tab **[Possible, built]**

A fourth tab on the mission map, **Custom Realms**, where installed mods add their own pages or entries: custom maps first, other content later. Each mod would describe itself (name, what it starts) and one shared script would draw the list, so mods do not each rebuild the map screen.

> **Works now:** a fourth realm on the mission map, with a diamond for each installed map. Each map has its own mission number (room for 55), name, story and picture, and leaves the real missions alone. Finishing one pays a random reward from the game's normal pools.
>
> **Still missing:** choosing the reward, an end cinematic, subtitles, music, and the map's name on the loading screen. Content other than maps is not started.

### Runtime modding
- Runtime extension through UE4SS and Lua where practical. **[Possible, built]**
- A more accessible alternative to relying entirely on opaque .pak workflows. **[Possible, built]**
- Support for adding and modifying game functionality. **[Possible, built]**

### Development support
- Game-specific autocomplete. **[Plausible]** *(the lists it needs can be made from the game on each person's own PC, so none have to be shipped. Not tried in an editor yet)*
- Verified examples from Minecraft Dungeons scripts. **[Possible]**
- SDK dumps and reflection data. **[Plausible]** *(the dumps hold game data, so sharing needs care)*
- Confidence and provenance information for generated documentation. **[Plausible]**

### Mod distribution
- Standardized mod packaging. **[Possible, built]** *(zip install, for pak, Lua and DLL mods)*
- Dependency management. **[Plausible]**
- Loading and compatibility handling. **[Possible, built]** *(the Mod Manager combines mods that change the game's text, and marks missions that other mods touch)*
- A consistent development workflow. **[Plausible]**

A runtime extension has already demonstrated the potential to add equipment slots to the game's existing six-slot system in under 200 lines of code. However, native registration and the final implementation remain unresolved.

The longer-term objective is to make the game's underlying systems accessible enough that other developers can build substantial content without having to independently reverse-engineer everything.

### Map-making algorithms for Dungeons Designer **[Plausible]**

*Added December 23, 2026.*

- **Escape checker:** a modified flood fill that checks for spots where people can escape the map or jump out of it.
- **Chokepoint finder:** a modified A* that finds chokepoints in maps, which are perfect spots for map region doors.

> **Looked up:** the Designer already walks a map from the Player start, to check that players can reach what opens each gate. The escape
> checker could build on that: add jumping and falling, then mark every spot where the walk gets over the edge.
>
> **Tested:** the need for it is real. In the 4096 x 127 x 4096 size test, the player walked off the edge of the map.
>
> **Idea:** A* finds one shortest route, so the finder has to block that route's narrowest spot and search again. A spot that every
> route needs is a true chokepoint. A "minimum cut" search gives the narrowest line between two places directly, and its width would be
> the size of the gate.

**Finding good spots**

- **Room splitter:** measures how far every spot is from a wall. Wide areas become rooms, narrow parts become corridors. Build this one
  first: the ambush, break point, secret and pacing ideas all get easier with it.
- **Ambush finder:** looks for rooms with enough open space, few ways out and a place on the main route. The chokepoint finder gives
  it the gates.
- **Break point finder:** looks for calm spots just after a fight or a chokepoint, spaced evenly along the route. Good for supply chests.
  > **Note:** the Designer can't place ordinary chests in our own maps yet, only reward chests from an ambush. It could mark the spots
  > now, but the supply chests themselves need that solved first.
- **Secret finder:** finds dead ends and scores them by how far off the main route they are. A longer detour deserves a better reward.

**Checking how a map plays**

- **Pacing line:** walks from start to end and shows where the fights, breaks and long empty stretches are.
- **Traffic map:** sends hundreds of pretend players through and colors the ground by how often it's used. Shows the parts nobody would
  visit.
- **Hidden spot checker:** the camera always looks down at the same angle, so a tall wall can hide players and mobs. This marks every spot
  where that happens.
  > **Found (December 23, 2026):** the angle is the same, but not the side. The game most likely turns the map, not the camera. A piece's
  > `rotations` in the level file lists the ways it may be turned. Creeper Woods' first piece is fixed at 0 and always starts the same
  > way. The F7 test map replaced its level file with one that has no `rotations`, and it started in different directions. So check all
  > four directions, or only one if the map's direction is fixed, and suggest the direction that hides the least.

**Building the land**

- **Smart zones:** cuts flat land into big zones and peaks into small ones, instead of making them all the same size (a "quadtree"). Could
  save the Open World (section 19) a lot of memory.
  *(Worked out December 23: for a 2048 region with peaks, about 900 zones of mixed sizes would bring 8.6 GB down to about 7.1 GB, without patching the game. With 20,000 zones it would be about 6.6 GB. The lowest possible is about 6.5 GB, because the game itself and the drawn surface take the rest. Tested the same day: 898 mixed zones loaded in about 40 seconds and brought 8.25 GB down to 7.2 GB. Zones fitted to the slopes, of any width and length, store another quarter fewer blocks: 7.1 GB. Measured what the rest is: the ground is about 30,000 small mesh parts of 16 blocks wide, and the bookkeeping for each part costs more memory than the blocks do. Parts of 32 blocks could save about another 0.8 to 1 GB, but that needs a change to the running game. Tried the same day with parts of 64: 5.8 GB, of which 3.7 GB in RAM.)*
- **Even scatter:** spreads trees, rocks and mobs so they look random but never clump up.

**A setting that goes with these**

- **Map direction:** random, or fixed one of the four ways. Today the Designer only fixes it when a map has parts that need it.

---

## 14. Technical Investigation and Implementation Considerations

> **Leads:**
> - [MCD Save Editor](https://github.com/CutFlame/MCDSaveEdit), MIT. It relies on DungeonTools, which is AGPL: learn the save format from it, but copy none of it into our MIT projects. Saves hold progress counters and mob kills.
> - [DungeonsLevelLoader](https://github.com/LukeFZ/DungeonsLevelLoader): loaded custom levels on older game versions. It shows no licence; its author gave permission on December 17, 2026. Some parts may come from flat20's work, which that permission may not cover. CCCode and Azuran have not given express permission for their work, so ask before using any of it.
> - Multiplayer idea: no server in charge. On joining, check both players run the mod, then send small messages such as "player one has this enchantment" for each side to apply.

The overhaul will require more than changing item statistics and configuration values.

Several systems may need direct modification or runtime extension.

> **Biggest open question:** can a script start another map from inside a map? Overworld entrances (19.3) and being pulled into another dimension (12.3) depend on it. Starting our maps from the mission map works. *(Yes, tested December 22: see below)*
>
> **Looked up (December 22):** it looks doable. In the code that was read, starting a mission checks for a loading screen and for another start already waiting. No check for being in camp was found, and camp and missions use the same player controller.
>
> **Tested (December 22):** the first try crashed, because the game keeps the request in an object only the camp has. With a stand-in for that object made first, starting Creeper Woods from inside Soggy Cave worked, with your character and gear. Not tried: finishing the second mission for its rewards, one of our own maps, or several jumps in a row.
>
> **Floors may not need it:** the Tower seems to keep its floors in one map, move players along, and remove the floors behind them. *(Tested December 22: three places in the Tower, each higher up, all reported the same map. A script can also load an extra map piece into a running mission and remove it.)* Mining and Endless floors (20, 12.2) could work the same way.

Important areas to investigate:

- Procedural\* arena destruction and dynamic navigation-mesh updates during active boss encounters. **[Plausible]** *(was Unsure: \*predetermined pieces exist, and the game is set to update where mobs can walk while it runs)*
- State-history recording and entity-position rollback for temporal rewind mechanics. **[Plausible]** *(was Unsure, for players and mobs. Tested December 22: a script put the player back to a remembered place and health. Mobs, and longer recordings, are untried. Slow motion works too: at 0.3 speed, 2 real seconds moved the game on by 0.6)*
- Multi-stage boss health-bar segmentation and sub-phase transitions. **[Plausible]** *(was Unsure: there is a boss health-bar component and health is an ordinary attribute. Tested December 22: the game's own `Barrier` value did not work as a second layer, hits went straight to health. A mob told to refuse death, then refilled for the next stage, is the next idea. Tested December 22: a zombie told to refuse death did not die. The refill between stages is untried)*
- Equipment registration and inventory structures. **[Unsure]** *(registration looks doable, see 5; the inventory side is not known)*
- Equipment serialization and persistence. **[Plausible]** *(was Unsure: there is somewhere to store data; idea: give each item its own ID, hidden in a field the save keeps, since added item fields are dropped; each item's `power` is a near-unique decimal that survived saves, so it could serve)*
- Enchantment assignment and restrictions. **[Possible]** *(gilding by script worked, with crashes)*
- Player stat calculation and stacking. **[Plausible]**
- Damage reduction calculations. **[Plausible]**
- Stamina and movement behavior. **[Possible, built]**
- Ranged weapon and quiver interactions. **[Plausible]** *(was Unsure: see 2.4)*
- Resource drops and NPC trading. **[Unsure]**
- Quest progression and reward handling. **[Plausible]**
- Season-pass progression and claim validation. **[Unlikely]**
- Multiplayer synchronization. **[Plausible]** *(was Unsure: see section 5. Two players with the same files have played one of our maps together)*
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
- Tuning of stamina costs, regeneration and exhaustion. A first version is released (4).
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
- Endless Mode scaling.
- The identity and structure of the new dimension.
- Technical requirements for expanding equipment slots and supporting new maps.

From sections 19 to 24:

- How high the ceiling on enemy scaling is.
- Other uses for redstone, besides crafting Depleted Redstone Cores (22).
- Whether The Beyond is the name of the whole new dimension, or one of the three themes in 12.3.

**Decided on December 22, 2026**

- Deep Mining and Endless Mode are two takes on the same idea; The Beyond is separate (12).
- The endgame unlock is most likely beating the game at Apocalypse +10 (12.1).
- Deep Mining opens earlier, after beating the game for the first time (20).
- Equipment changed with a Charged Redstone Core is called Overclocked (22).
- Rubies are rarer than diamonds, and diamonds are uncommon (6.1).
- Lapis is found with gold and below it, a few deposits with several pieces each (20.3).
- Being revived counts as a death for the 75% loss (20.4).
- Enemy scaling has a ceiling (20.2).
- Charged Redstone Cores are a crafting material (22).
- Depleted Redstone Cores are crafted from redstone, which can have other uses as well (22).

## 17. Adding New Enchantments **[Unsure]**

**Status:** Idea only. Adding new enchantments to the game has not been confirmed as possible.

- A Powerful or Ultimate look for it: **[Possible]** *(done for Acrobat, which has since gone back to a plain Powerful enchantment)*
- Behaving as described, run by a script of our own: **[Plausible]**
- Changing Pain Cycle itself into it: **[Unsure]**
- A brand new entry the game saves and shows as its own: **[Unsure]** *(a script can now add a number to one of the game's lists, which worked for missions, and new mission numbers now work for our own maps. For enchantments, the game looks up a table by number and every number is taken, so a new one means making that table longer. The Mod Manager already changes rarity and price in that table, so it would be the place to try)*

> **Looked up:** one number, 48 (`AlacrityAdjustment`), has no name, picture or class that could be found. It may be a leftover that could be taken over instead of adding a new one.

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

What has been learned about the game, as of December 22, 2026. The technical detail (names, addresses, code) is kept in private notes, because it comes from the game.

**Tested** means seen working in the game. **Built** means written but not confirmed there. Everything is single player on the Steam version unless noted. Health, damage and power from the December 22 tests are given as the screen shows them. Inside the game, health is 5 times that, and power 33 is stored as about 4.2.

### 18.1 Running mods

- **Tested:** UE4SS works with this game, but only if it is loaded after the game has started. The Mod Manager does that on Launch.
- **Tested:** loading it also needs a few fixes to the running game, so going between camp and missions doesn't crash. They are made for this one version of the game. The crash on quitting has not been seen since.
- **Tested:** loading a few seconds after launch also works, so mods are ready before the Start button. It was tried on two PCs and is an experimental switch in the Mod Manager. Loading even earlier crashed.
- **Tested:** small compiled mods (DLLs) load too. RewardFix, which lets our own maps pay a reward, is one.
- **Open:** why loading at startup crashes, and why mods sometimes don't load.
- **Tested:** pak mods change data and art. Scripts can also reach things paks can't, such as enchantments.

### 18.2 Stamina and movement (§4)

- **Tested:** stamina with sprinting and rolling, shown on the roll button. Rolls cost 30 of 100, sprinting 15 a second, refill 10 a second. Running dry exhausts you until 30.
- **Tested:** WASD movement, and attacking without walking. The last fix for click-to-walk taking over in combat is not confirmed.
- **Released:** jumping on Space for 20 stamina.
- **Open:** co-op. The mod was written around one player per PC, and what other players see has not been properly tested.
- **Tested:** Acrobat lowers stamina costs, Multi-Roll (now called Quick Recovery) refills faster, and armor with a longer roll cooldown doubles the roll cost.
- **Tested:** slow melee weapons make you 10% slower and quick ones 5% faster.
- **Tested:** effects that trigger on a roll still work.

### 18.3 Enchantments (§5, §17)

- **Tested:** their numbers can be changed. Thundering and Radiance were made to trigger on every hit.
- **Tested:** the level III limit can be raised to V. About 100 enchantments show new numbers at IV and V by themselves; only Chains V was tried in combat.
- **Tested:** an enchantment can be made Common or Powerful and priced higher. **Ultimate** is our own look on a Powerful one, with blue art and video. It works, but nothing uses it now.
- **Tested:** a script can gild an item, once per item. Crashes happened during testing.
- **Tested:** names, descriptions and icons can be changed with a pak (English only).
- **Not tried:** a brand new enchantment.

### 18.4 Weapons and combat (§2, §3)

- **Tested:** melee damage and range can be changed while playing.
- **Tested (December 22):** ranged damage is set on the arrow, not the bow. An ordinary arrow took about 9 health off a zombie. The same arrow with its own damage raised by a script took 107.
- **Tested:** the game can be asked for a weapon's attack speed.
- **Tested:** damage taken can be changed, but must be held, because the game writes it back.
- **Tested:** we can spawn enemies and they behave normally.
- **Tested (December 22):** a script can launch the game's own projectiles from anywhere, in any direction, in camp and in missions. Arrows hurt mobs. The Ghast's fireballs hurt players but spare mobs, unless one setting is turned off (12.5). Useful for traps, boss attacks and artifacts.
- **Tested (December 22):** a script can freeze one mob solid: speed 0, back to normal about 8 seconds later. The game's lighter freezing effect, put on by a script, only gave the look.
- **Tested (December 22):** one mob's speed can be set, 2.5 times or 0.3 times normal. The game took both, and neither was among the things that failed.
- **Tested (December 22):** a mob can be put on your side. The game then counts it as no enemy of yours and an enemy of other mobs. In two tries, one of the pair was dead within 5 seconds, once ours and once the other. The log can't say who hit it.
- **Tested (December 22):** slow motion (0.3 speed, measured), low gravity, and throwing the player into the air.
- **Tested (December 22):** a script can stop one enemy from thinking and walk it to a place of our choosing, which scripted bosses and scenes would need. It walked about 1,070 of 1,200 each time. One of three orders was refused, reason not known.
- **Tested (December 22):** a script can raise the player's maximum health and put it back, and the heart shows both. It went from 226 of 239 (94%) to 226 of 479 (47%), and back. The heart only redraws when the health number itself changes, so the change of maximum has to bring at least 1 health along. Announcing only the maximum looks the same on the heart, but the game puts its own maximum back and halves the health. Not tried: whether the new maximum lasts through a gear change or a new mission.

### 18.5 Saves and persistence (§5, §14)

- **Tested:** a save can be opened, changed and closed again with the game shut, using our own copy of MCD Save Editor.
- **Tested:** the game drops fields it does not know, including new ones on items. It rewrites the whole save.
- **Tested:** a mod can add yes/no "progression keys" while you play. They survive, but can't be removed or listed.
- **Tested:** the hidden character **name** field is our best storage. A mod wrote 16.7 million characters and read them back after a restart. It can be changed and cleared.
- **Built, not tested in game:** a store for mod data that writes to the name field and keeps a backup file.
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
- **Found:** the old custom map table (LukeFZ's loader) starts a level with a game console command. Our own maps no longer need it.
- **Found:** an [old community post](https://www.reddit.com/r/MinecraftDungeons/comments/j9l3gy/minecraft_dungeons_custom_levelsmodding_update/) reports custom clickable objects with their own menus, turrets and cutscenes. Not tried on today's version.
- **Tested:** our own map, made from nothing in the Designer, loads with its own level file while a real mission keeps its number: the mission's cinematic, spoken ending and reward chest all played, and the objective text and exit marker show. The game's level file is left alone.
- **Tested:** custom end rewards and modifiers. A daily trial's definition lent to Creeper Woods showed its modifiers on the map and applied them (1.5 times speed, player Ricochet, 50% of mobs Freezing), and the reward became a unique Diamond Sword.
- **Tested:** own name, story and loading picture (a pak): the mission map and loading screen showed them. The Designer's own dialog for it works in game too.
- **Tested:** our own maps under mission numbers of their own, in a fourth realm. Two were installed at once, each with its own diamond. They leave the real missions alone.
- **Tested:** those maps pay a random reward from the game's normal pools, with the help of RewardFix.
- **Tested:** mobs, fights, checkpoints, death zones, a player start and an end point on our own maps.
- **Tested in co-op (December 17):** two players with the same files played one of our maps together, and it worked. A player without the files crashes when the game tries to load the map. This was before the Custom Realms tab.
- **Tested (December 22):** a script can load an extra piece of map into a running mission and take it out again.
- **Did not work:** a chest placed as a region (the game keeps chests in a tile's map file), and the Designer's reward and modifier settings.
- **Open:** the Custom Realms tab in co-op, and whether the host's modifiers reach a player who doesn't have them.

### 18.8 Camp, quests and currencies (§6, §9)

- **Found:** an unused Quest Giver Room and merchant are in the files.
- **Found:** the game has a wallet for currencies, holding emeralds and gold. **Tested:** it does not accept a new one. Adding rubies did nothing in one test and crashed the game in another.
- **Likely:** a truly new kind of merchant needs new game code.
- **Tested:** a script added 100 emeralds, and put a copy of an item you carry in the inventory (common, no enchantments). It also gave a chosen weapon at a chosen power, but the rarity and enchantments asked for were ignored.
- **Tested:** a game effect can be put on the player and read back (Sweet Berry Swiftness: speed x 1.15 to 1.65). **Warning:** three similar effects (Swiftness Potion, Swiftfooted, Boots of Swiftness), put on bare, dropped speed by 1.0 instead (x 0.15), and were taken off again at once.
- **Tested:** the stash's equipment map can be read: 0 to 2 are the three hotbar slots, 3 melee, 4 ranged, 5 armor.

### 18.9 Still unsolved

- Emeralds flying off from pots. The old pak fix does not stop it.
- Multiplayer, for almost everything above (18.7 has what was tried).
- Keeping the mods from ever uploading to cloud saves. An idea exists (hide that screen), untested.

### 18.10 Looked up in the game's code

Found by name in the game's classes and functions on December 17, 2026. **Found** is not the same as working. Some of it has been tried since; 18.1 to 18.9 say what.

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

### 18.11 Checked for sections 19 to 24

Read from the game's files and our earlier tests on December 22, 2026. Nothing here was run in game that day.

- **Melee attacks:** a list of steps per weapon, each with its own time, damage, range, cone, stun, pushback and enchantment switches. Only damage and range have been changed in game.
- **Bows:** charge time, charged damage, rate of fire and arrow speed are settings of the weapon. Charge time was changed in game later that day; the rest is untried.
- **Overclocked tag** (the game's `UPGRADED`)**:** a saved `upgraded` field, an icon and the text are all in the game. Untried.
- **Names in the files:** Fighter's Bindings is `Gauntlets_Unique3`, the Elite Power Bow is `PowerBow_Unique1`, and Overcharge is `MultiCharge`.
- **Map size:** the largest piece found is 299 × 74 × 221 blocks.
- **Ores:** coal, iron, gold, nether gold, redstone, lapis, emerald, diamond and quartz are blocks in the game. No copper was found.

## 19. Open-World Environment and Procedural Terrain Import **[Unsure]**

**Status:** Concept development. Terrain generation has not been implemented. Converting Minecraft worlds was already done by the original devkit (19.2), and Dungeons Designer has its own importer since December 22. A Minecraft map made with it was played in the game on December 23, and it worked.

An additional possibility is to connect the game's existing handcrafted dungeons through a larger, explorable overworld.

Rather than constructing every outdoor environment manually, the project could use Minecraft world generation as a terrain-authoring tool, followed by a custom importer that converts generated terrain into Minecraft Dungeons-compatible map geometry.

The objective is to combine open-world exploration with the existing game's dungeon-based gameplay.

### 19.1 Procedural world generation [Unsure]

Minecraft's world-generation capabilities could provide a foundation for creating large natural environments.

Potential geographical features:

- Expansive plains and grasslands.
- Tall mountain ranges and foothills.
- Dense jungles and forests.
- Large oceans and coastlines.
- Rivers, valleys and lakes.
- Caves and underground systems.
- Natural plateaus and other unusual terrain formations.

A custom generation plugin or configuration system may be necessary to control the distribution and proximity of these features.

The goal is to make different geographical environments accessible within a reasonably explorable distance without producing unnatural biome transitions.

Biome placement should account for geographical and climatic conditions rather than relying exclusively on random distribution.

Potential considerations:

- Temperature and elevation.
- Moisture and precipitation.
- Mountain ranges and rain shadows.
- River systems and drainage.
- Gradual biome transitions.

Existing terrain-generation projects, such as Tectonic, could serve as references for the desired geographical scale and terrain characteristics. The intention is not to reuse their generation algorithms or incorporate generated worlds from those projects.

### 19.2 Minecraft-to-Dungeons terrain importer [Already done with the original Minecraft Dungeons Devkit]

A custom importer would convert Minecraft-generated environments into geometry that Dungeons Designer and Minecraft Dungeons can use.

Potential workflow:

1. Generate a small test environment in Minecraft.
2. Export its block, coordinate and height information.
3. Read and translate the exported world data.
4. Convert Minecraft blocks into compatible Dungeons geometry and materials.
5. Import the resulting environment through Dungeons Designer.
6. Test collision, navigation and performance in game.

A small test region, potentially 256 × 256 blocks, would be sufficient for an initial proof of concept.

> **Looked up:** that is about the size of the largest map piece found in the game's own files (299 × 221 blocks, in `sub_battlements`), so one region of that size as a single piece is not out of line. How a full piece of natural terrain performs is untried. The game works out where mobs can walk while it runs, and seems set to do that only near characters, which should help large maps.

> **Decided (December 22):** we made our own importer ("From Minecraft…" in Dungeons Designer) instead of patching in the original devkit's. Ours reads worlds from 1.2.1 to 26.4 and building files, and uses the original's block table (its licence allows that, with credit).
>
> **Tested in the game (December 23):** a Minecraft map brought in with our importer worked. So did the Great Hall, a map made with the older tools.
>
> **Tested (in the Designer only):** on the old "testing" world, all but 6 of the 4,146,560 blocks matched the original converter's, apart from lava, which we keep as still lava on purpose. It took half a second instead of 2 minutes 40. The doors, start and regions were in the same places.
>
> **Note:** a 256 × 256 piece can be about 76 blocks tall, a smaller one up to 125. Terrain, water, plants and buildings come along. Mobs, items and what is in chests don't.

The importer should eventually support separate processing of different content types:

- Terrain and elevation.
- Water and other environmental features.
- Vegetation.
- Structures and buildings.
- Points of interest and other placed objects.

These do not necessarily need to be implemented together. Terrain importing should be established before expanding into more complicated world content.

Preserving original coordinates would also be useful, particularly for transferring the positions of structures, landmarks and dungeon entrances.

### 19.3 Overworld structure and dungeon integration [Plausible]

The overworld would serve as an exploration space connecting existing dungeon content.

Potential locations:

- Physical entrances to existing dungeons.
- Naturally occurring cave systems.
- Abandoned settlements and ruins.
- Mining locations and resource deposits.
- Enemy camps and faction-controlled areas.
- Hidden locations and exploration objectives.

Existing dungeons could remain largely unchanged and be entered through physical locations in the overworld.

> **Idea (December 22): make the overworld part of the camp.** Missions already start from the camp, so entrances would not depend on starting one from inside another mission. (That crashed at first and works since the second try, see 14. So both ways are open.)
>
> **Looked up:** the camp seems to be a mission with extras. Its level file has the same layout, including a list for mob groups that is simply empty, and the script that runs it is built on the mission one, with the same mob loader. It already has doors into smaller areas of the same map (the house, the Nether room, the Tower's secret room). Dying there should put you straight back, without using up lives. Nothing found so far switches off mobs, damage or loot in camp.
>
> **Tested (you, before December 22):** mobs can be spawned and fought in camp.
>
> **Open:**
> - Whether mobs drop loot there.
> - The camp refills arrows and souls every 2 seconds. An overworld would want that off; it is an ordinary setting.
> - A mission would bring you back to the camp's start, not to the entrance you used. A script can move the player, so it could put you back.
> - A big overworld would probably load every time you return to camp.
> - Adding it behind a door, instead of replacing the camp, would keep the normal camp as a way out if something breaks.

This would allow the project to retain its existing handcrafted dungeon environments while introducing a different form of exploration between them.

The overworld could also provide additional opportunities for mining, quests, environmental conditions, enemy encounters and resource gathering.

Whether the entire overworld should exist as one continuous environment or be divided into interconnected regions remains undecided.

> **Tested (December 23):** a 4096 × 4096 world, 256 blocks high, loaded as one map cut into 256 zones. It took about 4 to 5 minutes and 25 GB of memory, too much for a normal PC. Most of the memory that is left after cutting it into zones probably goes to the drawn surface, which zones cannot shrink. So regions look like the way to go.
>
> **Tested (December 23):** a region of 2048 × 2048 with peaks took about 55 seconds to load and about 8.3 GB while playing, 5.8 GB of it in memory. That should fit a PC with 16 GB. 128 FPS on top of a peak.
>
> **Estimated, not measured:** 1024 × 1024 needs 4 to 5 GB and 15 to 20 seconds.
>
> **Tested (December 22):** a script can start another mission from inside a mission.
>
> **Tested (December 23):** two 2048 regions with a portal between them, 5 trips in a row. Each took 54 to 59 seconds, and memory stayed at 7.7 to 7.8 GB.
>
> **Tested (December 23):** the game has its own switch to leave out faces that point away from the camera. It saved about 0.2 GB, with no difference to see.
>
> **Tested (December 23):** leaving a 2048 × 2048 map for the camp gave its memory back within 2 seconds. So only one region is in memory at a time.
>
> **Looked up, for the look of the crossing:**
> - The game has ready-made ways through: Nether portals in nine styles (one is Creeper Woods), the End portal, cave and temple doors, the Tower's fire doors. The normal ones only lead to another spot in the same map, so a script would have to start the next map instead.
> - The game's own function for starting a map with a loading screen takes a fade-out and a fade-in time.
>
> **Plan for the look:**
> 1. Put borders where the view is blocked anyway: a cave, a gorge, a gate, a portal. Keep high peaks away from them: from the top of one you can see very far, although the fog hides most of it.
> 2. Copy a strip of the next region (about 50 blocks) behind the border as scenery. It should cost about 5% more memory.
> 3. Build the same few blocks around the door on both sides, so you come out where you went in.
> 4. Fade out, and use a picture of the region you are entering as the loading picture.
>
> **Idea for the story (December 23):** the Arch-Illager accidentally fragmented the world into its own bodies, so between them are long bridges, or something similar to that. Basically just a decently long walk: 30 to 60 seconds, whatever is needed. The next region gets built during the walk.
>
> **Idea (December 23):** no loading screen at all. The next region gets built while you play, behind something that keeps you busy (a tunnel, a lift, someone who talks too much), and then the door opens.
>
> **Looked up (December 23):** it doesn't look impossible.
> - The game builds a map's ground in background jobs and picks up the finished parts every frame. That was about 27 of the last test's 41 seconds.
> - It has an actor that builds a loose piece of ground when it is spawned, and a script can fill in its settings. It builds in one go, so every piece would be a short freeze: roughly 0.1 seconds for a small one (an estimate).
> - Enemy way finding is made while playing, only around those who need it.
> - Not known: whether you can stand on such a piece, whether removing it gives the memory back, and how to bring in what belongs to a map (enemies, chests, gates).
>
> **Tested (December 23):** a script added a piece of ground of 512 × 512 blocks while playing. The game stood still for 2.6 seconds, plus one slow frame of 1 second, and then you could stand on it. 256 × 256 took 0.7 seconds plus 0.3. Removing it gave most of the memory back. A zombie on it did not walk, because the game had no paths there: a map has a box for paths for every tile, and new ground has none. With a box of its own the zombie walked normally.
>
> **Found (December 23):** most of the time goes into solid blocks that nobody sees; air costs almost nothing. So new ground should be hollow: only the top few blocks, and enough under a step to close it.
>
> **Better idea (December 23):** "We priority load the closest chunks and lazy load the other ones, that way it doesn't even really need to be a long transition, we might not even need a transition, we make our own chunk loading, but for MCD."
>
> **Tested (December 23):** building all of 1024 × 1024 at once ran badly at every speed, but once it was there it cost nothing. So only what is around you should be built. A test world of 2048 × 2048 in chunks of 16 × 16 is made.
>
> **Tested (December 23):** the chunk loading works in the game: 5.5 ms for a chunk, 8.4 to 8.9 ms a frame, about 2.9 GB of memory against 7 for the whole map. The game then killed the player about 30 blocks from the start, where the start map ends.
>
> **Found:** the game kills everyone outside its own tiles, at any height, unless the level file has `"death-outside": false`. Then it builds invisible walls around the tiles instead, 40 blocks high, so a made world has to float above them.
>
> **Tested (December 23):** that works: no death and no wall, more than 200 blocks from the start map. With 128 blocks around the player there are small stutters, 64 is "quite good" on a decent processor.
>
> **Found:** every chunk border shows a bright line, because the game lights up the edge of any ground that ends. A chunk's file can also hold the ground beside it without drawing it, which should remove the line and makes the chunk cheaper. Made, and it loads; whether the lines are gone is not confirmed yet.
>
> **Tested (December 23):** 48 blocks around the player is probably the sweet spot. At 32 you can see ground appear in the top right corner. Loading what the camera sees, instead of a circle, is made but not tested yet.
>
> **Found:** about 93% of the time for one chunk is the game reading the textures of all blocks again, every time. A small mod that skips this is made.
>
> **Tested (December 23):** it works in the game. Making a chunk takes under 1 ms instead of 5, and even 128 blocks around the player at very high speed left no hole on screen.
>
> **Found (December 23):** a real Minecraft 1.18.2 world (Tectonic) can be turned into these chunks at its full height of 384 blocks, trees, water and snow included. 1312 × 1312 blocks take under a minute and 13 MB. Checked against the world itself, but not walked on in the game yet.
>
> **Tested (December 23):** an island of 64 pieces of 64 × 64 grew around the player in 16 seconds, with stops of 0.04 seconds each and 0.10 at most. At that pace a minute of bridge is good for about 1024 × 1024 blocks (counted on from the island, not tested). A whole 2048 region would take over 4 minutes this way, so that needs the game's own background builder.

---

## 20. Deep Mining Expeditions **[Plausible]**

**Status:** Concept development. The existing mining and resource systems have not been extended into this proposed expedition structure.

> **Decided (December 22):** this and Endless Mode (12.2) are two takes on the same idea, so one floor system of our own could serve both. The Beyond (12.3) is separate.
>
> **Decided (December 22):** Deep Mining opens after beating the game for the first time. That is much earlier than Endless Mode, which waits for Apocalypse +10 (12.1).
>
> **Looked up:** the game already unlocks Adventure when the Arch-Illager is beaten on Default, so it keeps track of that moment. It has a function that answers "is this difficulty completed?", which a script should be able to ask. Threat levels go up to 7.
>
> **Tested (December 22):** a script asked that question before and after the game was beaten on Default. The answer went from "not beaten" to "beaten" right away, in camp. So the lock can work this way.
>
> **Looked up:** the Tower's settings file already works in floors: each lists its map piece, reward kinds and challenges. It seems to keep the floors in one map and remove them behind the players, so mining floors could do the same without starting new maps (14). *(Since tested: the Tower does look like one map, and a script can add and remove a map piece, see 14. Floors of our own are untried.)*

Mining could become a form of endless progression, with players descending through increasingly deep cave layers.

The objective is to create a repeatable risk-and-reward activity in which players decide how far they are willing to venture before securing their accumulated resources.

Unlike ordinary resource gathering, the player would not immediately receive everything they collect.

Materials gathered during an expedition would be held separately from the player's secured inventory until they are deposited or extracted.

### 20.1 Depth progression [Plausible]

The cave system would continue deeper indefinitely, or at least for a substantial number of layers.

As players descend:

- Enemy density increases.
- Enemy threat and encounter difficulty increase.
- Ore rewards become more substantial.
- Ruby discovery becomes increasingly likely.
- The risk of losing accumulated resources increases.

The intention is to make deeper exploration increasingly attractive without making ordinary resource gathering dependent on reaching extreme depths.

### 20.2 Resource and difficulty scaling [Unsure]

Three independent scaling systems are proposed.

| System | Intended scaling | Purpose |
|---|---|---|
| Ordinary ore rewards | Linear, additive increases | Predictable resource progression |
| Ruby probability | Logarithmic | Increasingly valuable discoveries with diminishing returns |
| Enemy density and threat | Slow exponential | Gradually escalating danger |

Ordinary ore rewards could increase by approximately 25% additively at selected depth intervals.

Whether this occurs every layer or every five layers remains undecided. Increasing rewards through quantities rather than changing deposit density may also be easier to implement, as changing density could require replacing map objects at runtime or generating maps procedurally.

Ruby probability would follow a logarithmic curve rather than ordinary exponential scaling. This allows discovery chances to improve progressively without rapidly becoming excessive.

Enemy density and threat would follow a slow exponential curve.

The curves should be tuned independently. Their relationship is intended to create a natural farming sweet spot rather than a single universally optimal depth.

A major concern is preventing enemy scaling from eventually becoming a soft lock where deeper exploration is no longer viable.

> **Note:** with linear rewards and exponential enemies, the enemies always win in the end. That crossing point is the sweet spot, and also the soft lock.
>
> **Decided (December 22):** enemy scaling should have a ceiling. How high is open.

### 20.3 Geological depth bands [Unsure]

Different depth ranges could have different resource distributions, similar to the geographical variation in Stardew Valley's mining levels.

Rather than introducing a completely new material tier at every depth, existing resources would become more or less abundant depending on the region.

Potential differences:

- Copper-rich upper caves.
- Iron-heavy intermediate regions.
- More frequent gold and diamond deposits at greater depths. *(Diamonds stay uncommon even there.)*
- Lapis mixed in with the gold, and below it. *(Few deposits, several pieces from each.)*
- Different concentrations of redstone and other specialized materials.

Resource distributions should overlap rather than making materials disappear entirely when entering another region.

> **Looked up:** the game has blocks for coal, iron, gold, nether gold, redstone, lapis, emerald, diamond and quartz ore. No copper ore was found, so copper would need its own block or a stand-in.

The purpose is to provide different reasons to visit different depths.

Not every deeper region needs to contain a more powerful material. Resource abundance and specialization are sufficient.

Adding numerous new alloys or replacement material tiers is not currently a requirement.

### 20.4 Expedition losses and resource extraction [Plausible]

> **Looked up:** the haul would be our own count, and characters have an event for dying that a script could listen for. Untried.

Materials gathered during an expedition would remain unbanked until the player deposits them.

If the player dies, they lose 75% of their accumulated haul.

> **Note:** if this applies to every death, two deaths leave about 6% of the haul and three leave under 2%.

Importantly, this applies to dying, not exclusively to a complete party wipe. Merely escaping afterward through mechanics such as Ghost Cloak should not avoid the penalty.

> **Decided (December 22):** being revived counts as a death.

The intention is to prevent players from exploiting repeated deaths or easy escapes to eliminate the consequences of dangerous encounters.

This creates a distinction between secured resources and resources currently at risk.

The exact behavior of repeated deaths and the available extraction mechanisms remain undecided.

### 20.5 Mining and quest reward overlap

Mining and quests can award some of the same resources without being interchangeable activities.

Potential shared rewards include:

- Emeralds.
- Equipment.
- Occasional rubies.

Their primary identities remain different.

Mining is self-directed, repeatable progression involving accumulated resources and escalating risk.

Quests provide structured objectives, targeted rewards and defined accomplishments.

Overlapping reward availability allows players to pursue different activities without forcing participation in a single activity to obtain every resource.

---

## 21. Cave Raids **[Unsure]**

**Status:** Concept development.

The Illagers already have established connections to redstone technology and industrial environments through locations such as the Redstone Mines and Fiery Forge.

If mining introduces additional valuable materials and resources, it would make sense for the Illagers to take an interest in these underground operations.

Cave Raids could introduce dedicated raid floors or special encounters during mining expeditions.

### 21.1 Raid warnings and player choice

A major part of the encounter would be communicating the approaching threat before it arrives.

Players might hear distant explosions, heavy machinery and the movement of large numbers of Illagers.

For example:

"You can hear the thuds of Redstone Monstrosities and hundreds of Illagers rushing down the tunnels."

The player would then face a decision:

- Deposit their current haul and leave.
- Remain and confront the approaching force for additional rewards.

The raid should not necessarily be mandatory.

The accumulated value of the expedition makes the decision meaningful.

### 21.2 Raid encounters [Plausible] *(was Unsure: spawned mobs keep their AI, and fights work on our own maps)*

Potential enemies include:

- Large groups of Illagers.
- Redstone Monstrosities.
- Enchanted enemies.
- Specialized enemy combinations.
- Additional elite enemies supporting the raid.

The encounter could progress through successive waves, with increasingly dangerous groups and particularly valuable enemies.

> **Tested nearby:** 795 spawners making four zombies each ran surprisingly well, so large groups look realistic. Illagers in those numbers are untried.
>
> **Looked up:** the Redstone Monstrosity is a mob of its own, separate from the Redstone Golem. The game's level files use it in the Fiery Forge and the Tower. Several at once is untried.

Redstone Monstrosities would be especially important because they provide a connection to another proposed progression system.

### 21.3 Raid rewards [Unsure]

Cave Raids could provide rewards that are not ordinarily obtainable through mining.

Potential rewards:

- Charged Redstone Cores.
- Special equipment.
- Rare crafting materials.
- Exclusive equipment modifications.

Charged Redstone Cores would be a particularly important reward because they provide access to Overclocked equipment.

The intention is to make Cave Raids a meaningful reason to continue exploring dangerous depths rather than simply another source of ordinary ore.

---

## 22. Charged Redstone Cores and Overclocked Equipment **[Unsure]**

**Status:** Concept development. The existing equipment tag has been identified, but its proposed use has not been implemented.

Charged Redstone Cores could be used to apply a special modification to existing equipment, producing a category of equipment known as **Overclocked**.

The Redstone Monstrosity provides a potential lore explanation for the cores: they are the source of the energy that keeps the creatures alive.

Defeating these enemies during Cave Raids would provide an opportunity to recover their cores.

> **Decided (December 22):** the cores are a crafting material, not a currency.
>
> **Decided (December 22):** ordinary redstone, which is mined (20.3), is what Depleted Redstone Cores are crafted from (22.3). A Charged Redstone Core comes from charging one of those, or from a Redstone Monstrosity.
>
> **Open:** redstone can have other uses too. None are chosen yet.
>
> **Looked up:** inside the game's files, the Scatter Mines artifact is called Charged Redstone Mines. Players never see that name, so there is no clash, and the cores fit what is already there.

### 22.1 Overclocked equipment

Overclocking would provide equipment with special abilities rather than simply increasing its numerical statistics.

Potential characteristics:

- Distinctive equipment effects.
- Equipment-specific abilities.
- Additional interactions with existing combat mechanics.
- A recognizable visual identity.

The abilities should be relatively simple but effective.

The intention is not to create another ordinary enchantment slot. Overclocking should provide a separate form of equipment modification.

### 22.2 Existing equipment presentation [Plausible]

An unused equipment tag called `UPGRADED` exists in the game, apparently associated with an earlier version of the Blacksmith's equipment progression and a diamond icon.

This could potentially be repurposed.

Proposed changes:

- Replace the existing diamond artwork with a glowing redstone cube.
- Change the displayed label to `OVERCLOCKED`.
- Use the tag to identify modified equipment.

The extent to which the existing presentation can be reused remains untested.

> **Looked up:** every item in a save carries an `upgraded` yes/no field, and the game has a matching `bIsUpgraded` value, an icon for it and the text `UPGRADED`. All 16 items in the save that was checked said no. Setting it to yes could mark Overclocked items without storage of our own. Untried: whether the game keeps it, shows the tag, or treats the item differently.
>
> **Looked up (December 22):** the tag belongs to **Diamond Dust**, an older way to upgrade, not to today's Blacksmith. The game's text still says "Use Diamond Dust to upgrade the power level of a piece of gear." Its function is still there too: it works once per item, adds 2 to the power shown on screen, and sets the tag. Overclocking could use it as it is. Untried in game.
>
> **Name clash:** the game already has an enchantment called **Supercharge** ("Charged shots deal more damage and have more pushback"). Overcharge is an enchantment too.
>
> **Decided (December 22):** the equipment is called **Overclocked**. It was called Supercharged before. "Overclocked" is not used anywhere in the game's English text.

### 22.3 Depleted Redstone Cores [Unsure]

An additional possibility is crafting Depleted Redstone Cores from redstone and charging them through specific mission challenges.

For example, the Fiery Forge could contain a charging challenge involving its redstone bombs.

A player might need to:

1. Bring a Depleted Redstone Core into the mission.
2. Expose themselves to a direct hit from a redstone bomb.
3. Survive the resulting encounter without healing.
4. Successfully complete the charging objective.

This would provide an alternative way to obtain charged cores through gameplay challenges rather than exclusively through Cave Raids.

The exact requirements and whether this alternative acquisition method will be implemented remain undecided.

---

## 23. Diamond-Based Weapon Reconfiguration **[Plausible]** *(was Unsure: melee damage and range have been changed while playing, and the bow's charge has plain settings; the parry stays Unsure)*

**Status:** Design concept. Changing melee damage and range while playing is tested (18.4). So is a bow's charge time (December 22). Changing attack timing or attack order is untried.

Diamonds could be used for a new Blacksmith service that fundamentally changes how existing weapons function.

Unlike ordinary upgrades, this would not simply increase damage, attack speed or other numerical statistics.

Instead, the Blacksmith would modify intrinsic weapon characteristics, potentially changing attack sequences, defensive capabilities and the weapon's interaction with enchantments.

The intention is to provide alternative weapon configurations that support different playstyles while preserving the identity of existing weapons.

### 23.1 Elite Power Bow: Heavy Draw and Quick Release [Plausible]

The Elite Power Bow is designed around extremely powerful charged shots.

Its damage potential can become particularly substantial when combined with effects such as:

- Void Strike.
- Overcharge.
- Dynamo.

A proposed modification would remove its traditional charging requirement and allow arrows to be fired immediately.

However, the modified weapon would sacrifice the enormous single-shot damage potential associated with its original Overcharge-based combinations.

This would create two distinct configurations:

| Configuration | Characteristics |
|---|---|
| Heavy Draw | Slow, deliberate attacks with exceptionally high burst potential |
| Quick Release | Immediate firing and more responsive ranged combat, without the same charged-shot damage ceiling |

The objective is to change the weapon from a precision burst-damage weapon into a more immediate ranged option.

> **Looked up:** the Power Bow's file sets a charge time of 0.35 seconds, 3 times damage when charged, 0.42 seconds between shots and 2 times arrow damage. The Elite Power Bow is built on it and sets no charge values of its own, so it probably inherits them. Quick Release would lower the charge time and the charged damage. Lowering the charge time has since worked on another bow (2.3). Changing the charged damage is untried.
>
> Overcharge adds extra charge levels and Supercharge boosts charged shots, so Quick Release would probably leave both with little to do. Cooldown Shot also needs charged shots.

### 23.2 Fighter's Bindings: Parry and Counterattack [Plausible]

Another proposed modification would change Fighter's Bindings from an extremely fast attacking weapon into a defensive counterattack weapon.

The weapon could gain the ability to block or parry incoming attacks.

Successfully defending would lead into a powerful follow-up attack or slam.

The tradeoff would be a considerably slower attack sequence and delayed damage delivery.

This would fundamentally change the weapon's behavior and its interaction with enchantments.

> **Looked up:** normal Gauntlets, Soul Fists and Maulers have 7 attacks, ending in a slow one (0.7 seconds, 45 damage against 25). Fighter's Bindings has only 4 fast ones (0.125 to 0.15 seconds), with no slow finisher. So the slam could be that finisher, given back. **[Plausible]**
>
> No parry or block was found among the weapon's settings. The game does have a "blocking" switch for characters, which arrows check when they hit, and a function that makes a character invulnerable for a set time. A script could use either, then set off the slam. **[Plausible]** *(was Unsure)*
>
> **Tested (December 22):** the blocking switch stops projectiles only; melee gets through. So a parry needs something more for melee: the short invulnerability, or the setting for melee damage taken. That setting does not work: with it at 0, health still went from 293 to 208 in a fight. That leaves the short invulnerability.

### 23.3 Enchantment interactions

Enchantment activation is associated with specific attack events rather than necessarily triggering on every individual frame or animation.

Known trigger categories include:

- First attack.
- End of combo.
- Another trigger category that has not yet been identified.

> **Looked up:** each melee attack has three switches for enchantments: when the attack changes, after damage, and on release. All 57 melee weapons use only "after damage", on every attack. The other two are untried. "First attack" and "end of combo" were not found there, so they may belong to individual enchantments instead.

The modified Fighter's Bindings would not provide the same frequent enchantment activation opportunities as its original attack sequence.

Instead, enchantments would activate after the complete parry-and-slam sequence, which takes considerably longer than the original weapon's approximately 0.125-second hit interval.

This would change the relative effectiveness of enchantments and potentially create entirely different equipment combinations.

Weapon modifications should therefore account for their interaction with the game's existing enchantment event system.

### 23.4 Weapon-specific modifications

Not every modification should be universally applicable.

Different weapons have different attack structures, mechanics and enchantment interactions.

Potential restrictions:

- Modifications available only to particular weapon families.
- Different modification choices for individual weapons.
- Incompatible enchantments or mechanics where necessary.
- Meaningful tradeoffs between alternative configurations.

The objective is to make weapon customization a meaningful build decision rather than allowing every weapon to receive the same collection of upgrades.

---

## 24. Technical Investigation: Weapon Reconfiguration **[Plausible]** *(was Unsure: see the answer below)*

**Status:** Partly answered for melee. For ranged, the charge time and the arrow a weapon shoots have been changed in game (December 22). The rest is still to be tested.

> **Answer so far (melee, tested):** the game uses a live list of attacks on the player (`MeleeAttack.ActiveAttackVariants`). Changing damage and range there takes effect. Changing the weapon's own list (`ConfiguredAttackVariants`) did nothing.
>
> The same live list holds attack time, cooldown, cone, stun, pushback and the enchantment switches. Those are untried. Any change probably has to be made again after the weapon is swapped.
>
> **Ranged (looked up only):** a bow's `RangedAttack` settings hold the charge time, charged damage and rate of fire. Where the live copy sits is the first thing to find. *(Found and used December 22, for the charge time and the arrow.)*

Weapon definitions are supplied through the game's packaged assets and associated formulas.

It is currently unknown whether the properties responsible for their fundamental attack behavior can be modified reliably at runtime.

UE4SS provides access to Unreal objects and reflected properties, but this does not establish that Minecraft Dungeons exposes the relevant functionality in a usable or writable form.

Potential investigation areas:

- Weapon definition objects.
- Attack and firing properties.
- Charge and Overcharge calculations.
- Animation and attack sequences.
- Projectile creation.
- Enchantment trigger events.
- Runtime weapon initialization and configuration caching.

The existing 107 MB `UE4SS_ObjectDump - Dungeons.txt` contains Dungeons-specific object information, with stock Unreal Engine material filtered out.

Other available investigation resources include:

- Runtime memory dumps.
- Ghidra decompilation.
- UE4SS reflection and object information.
- Lua runtime experiments.

A JMAP dump was made on December 22, 2026. It adds property offsets, flags, class hierarchies and default values, and the address of each function, which leads straight to its code in Ghidra.

A particularly important distinction is whether weapon properties are read continuously or copied into runtime objects during equipment initialization.

If the game only reads a value when a weapon is initialized, changing the original definition afterward may have no effect on an already-equipped weapon.

The initial experiment should therefore be to identify and modify one property of an existing weapon's attack behavior, then verify whether the change actually affects gameplay.

The Elite Power Bow would be a suitable initial test case.

The possibility of implementing entirely different attack sequences, such as the Fighter's Bindings parry modification, is a substantially larger technical challenge and should be investigated separately.

The feasibility of Diamond-based weapon reconfiguration should not be assumed until these tests have been completed.

---

## Conclusion

The overhaul is intended to address the original game's limitations as a connected set of systems rather than a collection of isolated balance changes.

Weapon viability, ranged combat, armor specialization, enchantments, stamina, mining, currencies, quests and environmental conditions should reinforce one another.

The progression systems should give players greater control over their builds, while the difficulty and endgame systems provide reasons to keep developing those builds.

The longer-term ambition extends beyond the overhaul itself: a community development toolkit that makes Minecraft Dungeons substantially more accessible to modders and content creators.