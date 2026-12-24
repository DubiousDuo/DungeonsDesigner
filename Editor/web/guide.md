# Dungeons Designer guide

You don't need this to use the Designer. It is for when you want to know more.

## Problem?

| What you see | What to do |
| --- | --- |
| My change isn't in the game | Close the game, press **Build mod**, then start the game again. |
| "The game is still using this mod" | Close the game and build again. |
| "This map has no Player start" or "no Exit door" | Add the missing one with **Make Region**. |
| My map isn't in Custom Realms | Start the game with the Dungeons Mod Manager, and restart it after every build. |
| A map sends me back to camp | Import a map: turn on **Compatibility mode** and put it in again. Your own map: check its Exit door. |
| A gate doesn't open | It needs the same letter as its lever, beacon, fight or ambush. |
| A locked gate stands across the opening | Select it, tick **Turn it** and build again. |
| Another mod stopped working | Both change the same mission. Use one at a time. |
| I want the original game back | Close the game and press **Uninstall mod**. Your work is kept. |

## Your first change

1. Choose a map on the left. The camp is `lobby001`.
2. Press **Prefab mode** to move, turn, copy or add shops and objects, or **Build mode** (B) to place and break blocks. E
   opens the block list.
3. Close the game and press **Build mod**.
4. Start the game and visit the map.

Your changes are saved as you go. The game's own files are never changed.

## Undoing things

- **Undo** and **Put back** reverse single changes.
- **Reset this location** puts the open map back to the original.
- **Uninstall mod** takes everything out of the game and keeps your work in the Designer. Close the game first.

## Making a new map

**New map…** asks for a name and a size, from 16 to 400 blocks wide and deep and 16 to 96 high. The size can't be changed
later. You start with a flat floor, a wall around it, a door, and the player's start in the middle.

There are two ways to play it:

- **Build mod** puts it in the place of Creeper Woods. Choose Creeper Woods on the mission map. **Uninstall mod** brings the
  original back.
- **Build as its own map** adds it to Custom Realms and leaves Creeper Woods alone. This needs UE4SS.

**Name, story and picture…** sets the map's name, story, objective text, loading picture, sky and music. Anything left empty shows
Creeper Woods' own. With no music chosen, a Custom Realms map is silent. Pictures are cut to 16:9, and text is English only.

## Regions

A region is a box that makes something happen. **Make Region** (V) adds one where you are looking. Regions work on your own
maps only.

- Click a region to select it, and drag it to move it. Hold Shift to move it up and down.
- Drag the yellow boxes to resize it.
- Delete removes it. Ctrl+C, X and V copy, cut and paste. Ctrl+Z and Ctrl+Y undo and redo.

| Type | What it does |
| --- | --- |
| Player start | Where players appear. Every map needs one. |
| Exit door | Goes in the opening of a wall. Every map needs one, or the game sends players back to camp. |
| End point | Reaching it finishes the map. |
| Exit gate | A gate players open to finish the map. |
| Checkpoint | Where players come back after dying or falling. |
| Mobs standing here | Mobs that are there from the start. |
| Fight | Mobs players have to beat to go on. |
| Ambush | Mobs that appear when a player steps in, or after an objective. See [Ambushes](#ambushes). |
| Reward chest | Appears when an ambush is beaten. See [Ambushes](#ambushes). |
| Gate, Lever, Beacon | See [Gates and keys](#gates-and-keys). |
| Key, Locked gate | See [Gates and keys](#gates-and-keys). |
| Loot | The game picks what appears, often pots with emeralds. |
| Death zone | Touching it counts as falling out of the map. |
| Freezing water | The floor under it becomes water. Falling in freezes a player, then counts as falling out of the map. |
| Invisible wall | Blocks players, as high as the area is. |

Finishing a map that takes Creeper Woods' place counts as finishing Creeper Woods, and gives its reward.

## Gates and keys

Things that belong together share a letter, A to H.

### A gate with a lever

1. Make a region in an opening and choose **Gate**. Make it as wide as the opening.
2. Pick a style. Each style comes in certain widths. If yours isn't one of them, the gate gets the next size up.
3. Make a second region, choose **Lever or button**, and give it the same letter.

A beacon, a fight or an ambush opens a gate the same way. With a fight or an ambush, the
gate opens when the mobs are beaten.

An ambush can also be a trap. Select the gate and set **Before the ambush** to **Open**: players walk through, the ambush
starts, and the gate shuts until they win. **Stone slab** and **Stone door** can't shut again, so pick another style for a
trap. If it is set to **Shut**, put the ambush where players can reach it.

One letter can have several gates and several levers. Players then have to use every lever. In styles made for one width
only, gates that share a letter must be equally wide.

Of the ambushes that start when a player steps in, only one can use a letter. A pasted copy has no letter if its letter is
taken.

### A locked gate with a key

1. Choose **Locked gate** in an opening 9 blocks wide.
2. Choose **Key** where the key should be, and give both the same letter.

The colour of the key follows the gate. With several Key regions of one letter there is still one key, at a random one of
those places.

### Which way things face

The Designer shows gates, levers and beacons where the game should put them. Levers, locked gates and exit gates always face
the same way, so build the wall or opening to suit. If a locked gate or exit gate stands across its opening in the game, tick
**Turn it** and build again.

### Order of objectives

Fights, levers, beacons and locked gates are objectives, done in the order they were made. **Earlier** and **Later** change
that. An End point or Exit gate always comes last. With several of them, players have to do every one, and **Earlier** and
**Later** set which comes first. An ambush is an objective only when it starts after another one.

If a gate would shut players off from what opens it, the Designer says so when you build.

## Ambushes

Players can't see the area of an ambush. **Starts** sets what sets it off:

- **When a player steps in:** once, the first time.
- **After the objective before it:** it is an objective itself. For an ambush that starts with a button, make a **Lever or
  button**, then the ambush.

With several **Waves**, the next one comes after **Seconds between waves**, or as soon as the last one is beaten.

**Effect at the start** plays once in the middle of the area: ice, vines, water or a whirlwind. Only one ambush in a map can
show it. An ambush that is an objective comes first.

In a map with one ambush, its mobs spread over the area. With several, each ambush's mobs come from the middle of its area,
so keep that spot clear.

### A boss fight

1. Make an **Ambush** with plenty of room and set **Kind** to **Boss fight**. It then plays the boss music.
2. Add 1 boss as its mob: `redstonemonstrosity`, `namelessking`, `cauldronboss`, `archillager`, `jungleabomination`,
   `wickedwraith`, `mooshroommonstrosity` or `geomancerancient`.

### A reward chest

Make a **Reward chest** and give it the same letter as the ambush. The ambush has to start when a player steps in, and
leaves one chest.

## Custom Realms

**Build as its own map** gives your map a mission number of its own. It appears as a diamond in a fourth realm on the mission
map.

- It needs UE4SS. The [Dungeons Mod Manager](https://github.com/DubiousDuo/Dungeons-Mod-Manager) can install it, and starts the
  game with it.
- Each map is one file, `zz_Designer_<map>.pak`, so building one leaves the others alone. The Mod Manager can turn them on and
  off. **Build mod** takes them all out of the game, and the other way round. **Build as its own map** puts each back.
- A finished map pays a random normal reward.
- Your map has Creeper Woods' look and sound, and no end cinematic.
- Play offline and alone. Multiplayer is not supported.

On a game mission's map, the same button packs your version of that mission and leaves the original file as it is. Objects you
moved are the exception: they also move in the original.

The build adds two mods to the game's UE4SS `Mods` folder: **CustomRealms**, which shows the realm, and **RewardFix**, a small
`.dll` that lets your map give a reward. RewardFix switches itself off if the game's version is not the one it knows. Its
source and SHA-256 are in `Native\RewardFix`. Because it patches the running game, a virus scanner may warn about it.
**Uninstall mod** removes both, along with your maps. How the realm is shown can be changed in `CustomRealms\mode.txt`.

## Maps from Minecraft

**From Minecraft…** turns part of a Java Edition world into a map, or a building file (`.schem`, `.schematic`, `.litematic`,
`.nbt`). Your world is only read, never changed.

1. Choose the world and the part you want, up to 400 x 400 blocks. X and Z are on Minecraft's F3 screen.
2. Leave the heights empty for the surface. In a cave or the Nether, set the highest Y just above your head, or its roof covers
   everything.
3. Press **Make the map**.

You get a map with a Player start, an Exit door and an invisible wall around it. A note says which blocks were swapped for the
closest match and which were left out. If little of the map can be reached, the start is probably on a roof: move it.

Mobs, items and chest contents are not included. Bedrock Edition and Cubic Chunks worlds can't be read.

**Built for the old Dungeons Mod Kit** is for worlds made for that tool. It reads their areas, doors, regions, barriers and
stand-in blocks.

## Importing a map

**Import a map…** opens a map somebody made with other tools, from its `.pak` or `.zip`. You can look at it, edit it, and press
**Put in the game** to play it in Custom Realms.

If a map sends you back to camp, turn on **Compatibility mode** and put it in again. Ask the map's author before you share a
changed copy.

## Whole map and in-game view

**Whole map of a mission** shows a mission's pieces joined together. Click a piece's name to edit it there. Where the game picks
pieces at random, you see one layout that fits. Side areas are not shown.

**In-game view** shows the map with the game's own camera. Walk with the movement keys. Left click breaks a block, right click
places one, E picks blocks, and B leaves.

## Using other mods

Two mods that change the same mission can't both work. Two mods that change the game's text need the Dungeons Mod Manager, which
combines them.

## Known limits

- Your own maps can't have chests, scripts, or a reward you choose.
- Custom Realms maps have no end cinematic or subtitles, and no name on the loading screen.
- A copied merchant shares the original's stock.
- Fire blocks, piston heads, redstone wire colour and the enchanting table's book don't show in the game. The added fire object
  works in the camp only.
- The Designer's view is close to the game, not identical.
- In a whole map you edit one piece at a time, and nothing can cross from one to the next.

## Your files

- `Projects\mod.json` holds your changes, and `Projects\Maps` your own maps. Back these up.
- `settings.json` holds your game key. Never share it, or the `Game files` folder.
- To change folders, open **Settings** and choose **Game files and folders**.
