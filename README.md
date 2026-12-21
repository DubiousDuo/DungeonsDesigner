# Dungeons Designer 0.1

A map editor for Minecraft Dungeons. It runs on your PC.
An unofficial fan tool, not made or endorsed by Mojang or Microsoft.

## Start
1. Download `DungeonsDesigner-0.1-windows.zip` from [Releases](https://github.com/DubiousDuo/DungeonsDesigner/releases)
   or NexusMods, and unzip it. There is nothing else to install.
2. Open the `DungeonsDesigner` folder and run `DungeonsDesigner.exe`. Your settings and projects are kept in that folder.
   (Windows may warn about an unknown publisher: the file is not signed.)
3. The first time, check the game folder, paste your key and press **Start**. Unpacking takes a while.

To change folders later: **Settings > Game files and folders**.

## You need
- Windows
- Minecraft Dungeons (tested with the Steam version only)
- About 5 GB free for the game's files
- Minecraft Dungeons AES key

## Make your first change
1. Pick a map in the list on the left. The camp is `lobby001`.
2. Press **Prefab mode** to move, turn, copy or add shops and objects, or **Build mode** (B) to place and break
   blocks. E opens the block list.
3. Close the game, then press **Build mod**.
4. Start the game and visit the map.

Your changes are saved in `Projects\mod.json`. The game's own files are never changed.

## A new map from nothing
Press **+ Create empty map…** above the list, name it and choose a size (small, medium, large, about the size of Fiery
Forge or Arch Haven, or your own numbers: 16 to 400 wide and deep, 16 to 96 high). The size is chosen once, when the map is
made. You get a flat floor with a wall round it, one door in the wall and the player's start in the middle. Build on it,
then press **Build mod**. Your map takes Creeper
Woods' place: pick that on the mission map to play it, and press **Uninstall mod** to get the real one back.
Your maps are kept in `Projects\Maps`.

**Make Region** (or **V**) puts a region where you are looking, on your own maps only. Set its size and pick a type:
mobs standing there, a fight to clear, an end point, player start, checkpoint or death zone. Then **Build mod**.
Click a region to choose it, drag it to move it (hold Shift to move it up and down), and drag the yellow boxes on its
corners, top and bottom to resize it. **Delete** or **Backspace** removes the chosen region. **Ctrl+C**, **Ctrl+X** and
**Ctrl+V** copy, cut and paste it (where you look), and **Ctrl+Z** / **Ctrl+Y** undo and redo region changes.
A new map starts with a **Player start** and an **Exit door** region (in the opening of its wall), like any other
region: move, resize, copy or delete them. A map with no Player start or no Exit door can't be built (an error says so). Without an **End point** region nothing ends the map: leave through the menu. Finishing a map pays out Creeper Woods'
end chest (the game counts it as completing Creeper Woods).

**Name, story and picture…** (above Make Region) sets what your map is called in the game, its story, the words of its
objectives and its loading picture. A map that takes Creeper Woods' place replaces Creeper Woods' words and loading
picture while the mod is in the game; a box left empty keeps Creeper Woods' own. A picture is cut to 16:9. Text is
English only. Each map's pak holds the game's own text with only your map's words changed. Two mods that change words
would wipe each other out, so use the Dungeons Mod Manager (it combines them and warns about clashes).


## A map of its own: Custom Realms
**Build as its own map** packs your map under a file name and mission number of its own (200 and up) and leaves
Creeper Woods as it is. Your maps then appear as a diamond in a fourth realm on the mission map, beside the game's
three, and you start one from there.

- It needs UE4SS in the game (the Dungeons Mod Manager can install it).
- The build puts two things in the game's UE4SS `Mods` folder: **CustomRealms** (a script that adds the realm) and
  **RewardFix**, a small `.dll` that lets your map pay a reward at the end. It is the only compiled part: its source
  is `Native\RewardFix` and the README there has its SHA-256. It checks the game's code before it does anything and
  switches itself off if the game is not the version it knows. Like every UE4SS mod it can look like malware to a
  scanner, because it patches the running game in memory.
- Each map is a pak of its own, `zz_Designer_<map>.pak`, with a small file inside that names the map. Building a map
  replaces only that map's pak, so your other maps stay. The Dungeons Mod Manager lists them: turn a map's pak off or
  delete it and its diamond goes (the Designer also writes the list when it builds).
- Restart the game after building. **Uninstall mod** (with the game closed) removes every map of its own, the realm and
  RewardFix.
- A custom map pays a **random reward** from the game's normal pools. You can't choose it yet.
- Your map borrows Creeper Woods' look and sound. Its end has **no cinematic, subtitles or music**, and the loading
  screen's "Travelling to" name is blank.
- Play offline and solo. Multiplayer is untried.

Settings for how the realm is shown are in `CustomRealms\mode.txt` in the same folder (the build writes a default and
never overwrites yours).

## Build as its own map for a game mission
The same button on a game mission's map packs your version of that mission under a file name of its own and leaves the
real level file as it is. When you pick the mission, a small script has the game ask for your file instead. It needs
UE4SS. **Uninstall mod** gives the real one back. Tile and mob changes go into your copy. Moved props and
objects are in files the real map shares.

## Whole map
Pick a mission in **Whole map of a mission** above the list to see its tiles joined. Click a tile's name in the view
to edit it there, or pick it from the list to see it by itself. Where the game picks tiles at random, one layout that fits is shown. Side areas are not in it.

## In-game view
**In-game view** shows the map from the game's camera, with its bar along the bottom. Walk with the movement
keys. Left click breaks the block under the cursor, right click places one, E picks blocks, the wheel zooms, B leaves.

## Undo
- **Undo** / **Put back**: reverse changes in the editor.
- **Put this location back as the game has it**: reset the open map.
- **Uninstall mod**: the game is as before; your changes stay in the project. Close the game first.

## Know before you use it
- Play **offline** with mods.
- The mod replaces whole level files, so another mod that changes the same level will clash with it.
- `settings.json` holds your key. Don't share it, or the `Game files` folder.

## Not working yet
- **Choosing a reward or changing the rules** (speed, damage, mob enchantments) for your map. A first try did nothing, so the
  settings are left out of 0.1.
- **Chests in your own maps.** The game places a chest as an object in a tile's map file, which the Designer can't
  make yet. (A region that tried to give one with a fight did nothing.)
- Custom Realms maps: no choice of reward, no end cinematic, subtitles or music, and a blank loading-screen name.
- A copied merchant shares the original's stock.
- Fire blocks, piston heads, redstone wire colour and the enchanting table's book don't show in game.
- The added fire object works in the camp only.
- The viewer is close to the game, not identical.
- No scripting, or changing which tiles a mission is made of.
- In the whole map, one tile is edited at a time: nothing can be placed or dragged across a tile edge.
- Mobs on a single spawn spot and changed chests are new and little tested. Fight regions have had little play.

## Running it from source instead
You do not need this to use the Designer: it is for reading or changing the code.

It needs [Python](https://www.python.org/downloads/) 3.9 or newer (made with 3.13). Tick **Add python.exe to PATH** when
installing it.

1. Download the source (**Code > Download ZIP** on GitHub) and unzip it into a folder of its own.
2. Run `Editor\Open Viewer.bat`. It opens the editor in your web browser. Keep its window open while you work.

To build the .exe yourself, run `python -m pip install pyinstaller pywebview`, then `build.bat`. Settings kept by the
browser, such as key binds, don't carry over to the .exe's window.
