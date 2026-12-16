# Dungeons Designer

A map editor for Minecraft Dungeons. It runs on your PC and opens in your web browser.
An unofficial fan tool, not made or endorsed by Mojang or Microsoft.

## You need
- Windows
- Minecraft Dungeons (tested with the Steam version only)
- [Python](https://www.python.org/downloads/) 3.9 or newer (made with 3.13). Tick **Add python.exe to PATH** when installing
- About 5 GB free for the game's files
- The game's AES key: search the web for "Minecraft Dungeons AES key"

## Start
1. Unzip the download into a folder of its own.
2. Run `Editor\Open Viewer.bat`. Keep its window open while you work.
3. The first time, check the game folder, paste your key and press **Start**. Unpacking takes a while.

To change folders later: **Settings > Game files and folders**.

## Make your first change
1. Pick a map in the list on the left. The camp is `lobby001`.
2. Press **Prefab mode** to move, turn, copy or add shops and objects, or **Build mode** (B) to place and break
   blocks. E opens the block list.
3. Close the game, then press **Build mod**.
4. Start the game and visit the map.

Your changes are saved in `Projects\mod.json`. The game's own files are never changed.

## Whole map
Pick a mission in **Whole map of a mission** above the list to see its tiles joined. Click a tile's name in the view
to edit it there, or pick it from the list to see it by itself. Where the game picks tiles at random, one layout that fits is shown. Side areas are not in it.

## In-game view
**In-game view** shows the map from the game's camera, with its bar along the bottom. Walk with the movement
keys. Left click breaks the block under the cursor, right click places one, E picks blocks, the wheel zooms, B leaves.

## Undo
- **Undo** / **Put back**: reverse changes in the editor.
- **Put this location back as the game has it**: reset the open map.
- **Take mod out of game**: the game is as before; your changes stay in the project. Close the game first.

## Know before you use it
- Play **offline** with mods.
- The mod replaces whole level files, so another mod that changes the same level will clash with it.
- `settings.json` holds your key. Don't share it, or the `Game files` folder.

## Not working yet
- A copied merchant shares the original's stock.
- Fire blocks, piston heads, redstone wire colour and the enchanting table's book don't show in game.
- The added fire object works in the camp only.
- The viewer is close to the game, not identical.
- No scripting, new maps or changing which tiles a mission is made of.
- In the whole map, one tile is edited at a time: nothing can be placed or dragged across a tile edge.
- Mobs on a single spawn spot and changed chests are new and little tested.
