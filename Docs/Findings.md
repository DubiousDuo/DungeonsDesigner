# Findings

Two notes from 17 December 2026, put together on 22 December. They say what was known that day; later results are in
`Design Doc.md` and `Roadmap.md`.

## Design doc rating changes

I looked these up in the game's code and files. **Nothing here was run in game.**
"Plausible" means the game seems to have what is needed, not that it works.

### Unlikely → Unsure

- **Flanking and coordinated enemies.** There is a "walk to this spot" function we could try on spawned mobs. Their own AI may just override it.
- **Season Pass.** The real one is still Unlikely. A reward track of our own is Plausible.

### Unsure → Possible

- **Character-wide enchantments (skill tree).** Correction to my first list, which said Plausible. The sweat test had already put one of the game's effects on your character, so this is closer to done than I wrote.

### Unsure → Plausible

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

### Plausible → Possible

- **Custom Realms tab.** Our test button already showed up and was clicked.
- **New maps** are now marked **built**.

### Found, no rating change

- **Endless Mode (12.2).** The game already has a Tower with a floor list in a plain file, plus an endless level and a table that scales mob health, damage, loot and more. Still Plausible until a change to them is tried.

### Later in the day

- **Endless Struggle table decoded.** It is probably the Apocalypse-plus scaling, not the Tower's. Mob health and damage rise from level 5, and several knobs (mob count, XP, loot, shop prices) are switched off.
- **The Tower** is mission 154 but seems to need an online config. Untried.
- **Brand new enchantment** moved Unlikely → Unsure: enchantments are found through a list of asset paths and a number list we may be able to extend.
- **Designer:** a "Name, story and picture…" dialog is built and checked outside the game.

### From your test results (December 17, evening)

- **Emeralds added** worked, and so did **adding an item** (a copy of your Boots of Swiftness). Selling for emeralds, emerald rewards and specific weapon rewards are now **Possible**.
- **Trial modifiers and rewards** worked: speed 1.5, Ricochet on the player, 50% Freezing mobs, and a unique Diamond Sword. More consequential modifiers and better rewards (Daily Trials) are **Possible**. Ricochet on the player confirms an entry point for character-wide enchantments.
- **A speed effect** worked (Sweet Berry, +0.5). Three similar effects slowed me to 0.15 when applied bare, so effects need care.
- **The enchantment finder** holds one path, a folder. A new enchantment might be picked up from a pak file in that folder. Untried.

### Also confirmed

- **Own map name and loading picture** work in the game (your report).

### Did not move

- **Smarter enemy AI** stays Unlikely. The AI appears to be compiled into the game.
- **A brand new enchantment** stays Unlikely.
- **Ender Dragon** stays Unsure. I found no dragon model or code.
- **Armor slots** stay Unsure. The slot list is something we might be able to add to, but the inventory may not accept it.

### How to get more to "Possible"

The test mod for three of these is installed (see the chat for how to run it):

1. Add 100 emeralds.
2. Make you faster for a minute with one of the game's effects.
3. Put a copy of a weapon or artifact in your inventory.

Tests 1 and 3 change your character's save. Back up your characters first.

## Own name, art and rewards

Both are built and installed. **Neither has been tried in the game.**

### Run it
1. Close the game, start it again. Use your **spare character**.
2. Look at Creeper Woods on the mission map.
3. Pick it and play your map to the end. Open the chest.

### What to check

| Where | Name and art | Rewards |
|---|---|---|
| Mission map | Creeper Woods is called **My Arena**, with new story text | |
| Loading screen | A drawn night-sky picture saying **MY ARENA** | |
| In the level | Objective reads **My Arena: Reach the far side** | You run clearly faster (1.5x) |
| End chest | | A **unique melee weapon** |

The speed change only happens if today's trials include one that changes player speed.

### To undo
Say "take the tests out". By hand: delete `zz_MapLook.pak` from `Paks\~mods` and the `RewardProbe` folder from
`ue4ss\Mods`. Your map stays installed.

### What I found

**Name and art**
- The name, story and objective lines are entries in `Game.locres`. Changing them renames Creeper Woods while the
  pak is in, which is fine because picking Creeper Woods starts your map anyway.
- Your Movement Mod changes the same file. The new one is built on top of yours, so Multi-Roll keeps its wording.
  The Dungeons Designer would have to do the same for other players' text mods.
- The loading picture is one 1920x1080 image per mission, easy to overwrite with any picture you like.
- English only for now. The cinematic and spoken lines are still Creeper Woods'.

**Rewards** (four routes, best first)
1. **Borrowed trial** (this test): sets rarity and item type for the end chest, plus modifiers. It crashed the game
   on our made-up mission number, so this checks whether it behaves on a real one.
2. **Reward for clearing a fight:** the game's own levels can name an exact item (`"reward": [1, "FireworksArrowItem"]`).
   No script needed. Untried with other items, and our fights are untried too.
3. **Reward chests in the level:** data only; the game decides what's inside.
4. **A script that gives you an item** when you finish (`ItemStashComponent:ClientAddItem`). The most control and the
   most risk, since it writes to your character.

### Limits
- One map at a time.
- A borrowed trial only lasts until the game is closed, and the trials change daily.
