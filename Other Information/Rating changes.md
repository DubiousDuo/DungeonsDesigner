# Design doc: rating changes (December 17, 2026)

I looked these up in the game's code and files. **Nothing here was run in game.**
"Plausible" means the game seems to have what is needed, not that it works.

## Unlikely → Unsure

- **Flanking and coordinated enemies.** There is a "walk to this spot" function we could try on spawned mobs. Their own AI may just override it.
- **Season Pass.** The real one is still Unlikely. A reward track of our own is Plausible.

## Unsure → Possible

- **Character-wide enchantments (skill tree).** Correction to my first list, which said Plausible. The sweat test had already put one of the game's effects on your character, so this is closer to done than I wrote.

## Unsure → Plausible

- **Ammo saving and better quivers.** Arrow types and quivers are separate pieces in the game.
- **Ranged slowing and poison effects.** Enchantments that do this already exist.
- **Selling for emeralds, emerald rewards.** The wallet has an "add" function.
- **Crafting a chosen item.** There is an "add item to stash" function.
- **Lapis for a chosen enchantment.** Items have enchant functions.
- **Shelter from weather.** A script can check for a roof.
- **Enemies with altered abilities.** Trials already do this.
- **Puzzles in our own maps.** Levels already have click objects, triggers and gates.
- **Daily Trials.** The section was already Plausible; the summary table now matches.
- **Multi-stage boss health bar.** There is a boss health bar in the code.
- **Multiplayer syncing.** The chat might be usable to pass messages between players.

## Plausible → Possible

- **Custom Realms tab.** Our test button already showed up and was clicked.
- **New maps** are now marked **built**.

## Found, no rating change

- **Endless Mode (12.2).** The game already has a Tower with a floor list in a plain file, plus an endless level and a table that scales mob health, damage, loot and more. Still Plausible until a change to them is tried.

## Later in the day

- **Endless Struggle table decoded.** It is probably the Apocalypse-plus scaling, not the Tower's. Mob health and damage rise from level 5, and several knobs (mob count, XP, loot, shop prices) are switched off.
- **The Tower** is mission 154 but seems to need an online config. Untried.
- **Brand new enchantment** moved Unlikely → Unsure: enchantments are found through a list of asset paths and a number list we may be able to extend.
- **Designer:** a "Name, story and picture…" dialog is built and checked outside the game.

## From your test results (December 17, evening)

- **Emeralds added** worked, and so did **adding an item** (a copy of your Boots of Swiftness). Selling for emeralds, emerald rewards and specific weapon rewards are now **Possible**.
- **Trial modifiers and rewards** worked: speed 1.5, Ricochet on the player, 50% Freezing mobs, and a unique Diamond Sword. More consequential modifiers and better rewards (Daily Trials) are **Possible**. Ricochet on the player confirms an entry point for character-wide enchantments.
- **A speed effect** worked (Sweet Berry, +0.5). Three similar effects slowed me to 0.15 when applied bare, so effects need care.
- **The enchantment finder** holds one path, a folder. A new enchantment might be picked up from a pak file in that folder. Untried.

## Also confirmed

- **Own map name and loading picture** work in the game (your report).

## Did not move

- **Smarter enemy AI** stays Unlikely. The AI appears to be compiled into the game.
- **A brand new enchantment** stays Unlikely.
- **Ender Dragon** stays Unsure. I found no dragon model or code.
- **Armor slots** stay Unsure. The slot list is something we might be able to add to, but the inventory may not accept it.

## How to get more to "Possible"

The test mod for three of these is installed (see the chat for how to run it):

1. Add 100 emeralds.
2. Make you faster for a minute with one of the game's effects.
3. Put a copy of a weapon or artifact in your inventory.

Tests 1 and 3 change your character's save. Your characters are backed up in
`DevKit\Save backup 2026-12-17 before test mod`.
