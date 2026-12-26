# Dungeons Designer

A map editor for Minecraft Dungeons. Move shops, build with blocks, make your own maps, and play them in the game.

For Windows and the Steam version of the game. Play offline.

*An unofficial fan tool, not made or endorsed by Mojang or Microsoft.*

## You need

- Minecraft Dungeons and its AES key
- About 5 GB of free space

## Start

1. Download `DungeonsDesigner-0.2-windows.zip` from [Releases](https://github.com/DubiousDuo/DungeonsDesigner/releases) or
   NexusMods and unzip it.
2. Run `DungeonsDesigner.exe`. Windows may warn about an unknown publisher, because the file is not signed.
3. Check the game folder, paste your key and press **Start**. Unpacking takes a while, but only once.

## Your first change

1. Choose a map on the left. The camp is `lobby001`.
2. Press **Prefab mode** to move things, or **Build mode** (B) to place blocks.
3. Close the game and press **Build mod**.
4. Start the game and visit the map.

The game's own files are never changed. **Uninstall mod** takes your work out of the game again.

## What it can do

- Move, turn, copy and add shops, objects and pieces from other maps
- Make new maps with fights, ambushes, gates, levers, beacons, keys and checkpoints
- Check a map for dead ends, ways out and hidden spots, and scatter blocks and mobs over an area
- Turn Minecraft: Java Edition builds into maps
- Open a whole Minecraft world, build anywhere in it, and turn the part you like into a map
- Import maps other people made, to play or change them
- Show your maps as a realm of their own on the mission map (needs UE4SS)

## Problem?

| What you see | What to do |
| --- | --- |
| My change isn't in the game | Close the game, press **Build mod**, then start the game again. |
| "This map has no Player start" or "no Exit door" | Add the missing one with **Make Region**. |
| My map isn't in Custom Realms | Start the game with the [Dungeons Mod Manager](https://github.com/DubiousDuo/Dungeons-Mod-Manager), and restart it after every build. |
| Another mod stopped working | Both change the same mission. Use one at a time. |
| I want the original game back | Close the game and press **Uninstall mod**. Your work is kept. |

Everything else is in the app, under **Guide**.

**Never share `settings.json` or the `Game files` folder.** The first holds your key, the second the game's own files.

## Credits

The table of which Minecraft block is which Dungeons block comes from the Dungeons ModKit by DokucraftSaga (MIT licence; its
text is in `Editor\kitblocks.json`).

## Running from source

You need [Python](https://www.python.org/downloads/) 3.9 or newer (made with 3.13), with **Add python.exe to PATH** ticked. Then
run `Editor\Open Viewer.bat` and keep its window open while you work.

To build the `.exe`, see `BUILDING.md`. Key binds and other settings kept by your browser don't carry over to it.
