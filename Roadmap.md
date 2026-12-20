# Road to the full DevKit

Written 2026-12-16. "Unknown" means it has to be tried before it can be promised.

## What exists

| Area | State |
|---|---|
| 3D viewer of any tile, with objects, lighting, mob line-ups | Works |
| Prefab mode: move, copy, remove, turn, add from other maps | Works, much of it confirmed in game |
| Build mode: place and break blocks, selections, Block Groups | Works |
| Mobs and arena waves | Confirmed in game |
| One mob on one spawn marker, reward chest swap | Built, not tested in game |
| Chest kind on a map's own chest | Loaded in game; the drop fix is not tested |
| Build mod / take it out | Works |
| In-game developer menu (`Scripts`, UE4SS): spawn, weapons, emeralds | Exists, about 700 lines of Lua |
| Writing scripts from the DevKit | Nothing yet |
| Whole-map view, stitching | A mission's way through, tiles turned to join; click any tile to edit it there. No tiles overlap; 1 of 54 missions stops early (fieryforge) |
| Installing on another PC | Nothing yet |

## 1. Release 0.1

See `0.1 Checklist.md`. It comes first: it gets the kit into other hands. (It was called 1.0 until 2026-12-18;
**1.0 is now the full release**: everything below this section.)

## 2. Whole map

The game builds a mission as it loads: the level file lists sections, picks tiles for them and joins them at doors.
So one mission has many possible layouts.

| Step | What you get | Risk |
|---|---|---|
| A. Canvas | Put tiles side by side, snapping door to door; look at the whole thing | Low. Big layouts may draw slowly (not measured) |
| B. Edit in place | Click any tile on the canvas and edit it there, without opening it alone | Low to medium |
| C. Play your layout | The mission uses your tiles in your order | Works: repeated and swapped tiles; the sea must be moved to match |

For C, two routes:
- **One tile per section** in the level file. Keeps each tile's own objects. Unknown whether the game then lays
  them out as drawn.
- **Bake everything into one big tile.** The camp is 260x128x148, so large tiles do load. The objects in each
  tile's own map would have to be carried across, which isn't built.

A fixed layout gives up that mission's random layout.

**Confirmed in game (2026-12-16):** the game follows a section order we set. Arch Haven with its village section
listed twice gave two identical villages in a row (one tile per section, matching door widths, no side paths).
So the first route works.

An earlier test crashed on loading; cause not known. It used forest tiles the mission never loads, joined doors of
different widths and removed the mission's side areas. Find out which before offering free stitching.

**Also confirmed:** a swapped order (village before coast, doors of different widths) loads and plays, but flooded.

**Why it flooded** (measured in game with `Scripts\SeaProbe`, 2026-12-16):
- The sea is one huge flat mesh named `Water` in the start tile's own map, 4.35 blocks above that tile's base.
  The viewer doesn't draw it (it skips sheets over 100 blocks wide).
- Tiles are stacked by door height (start base 35, cave entrance 40, as predicted from the doors).
- The mission is then raised so its lowest tile sits at about height 20 (inferred from the numbers, not proven).
  Putting the village first made it the low point, 15 below the start, so start and sea rose 9 blocks above the
  side caves.
- So for any new order the editor must work out the heights and move `Water` to match. Confirmed in game (2026-12-16): sea lowered
  by 9 blocks, the side caves were dry.

## 3. Scripting

| Step | What you get |
|---|---|
| A. Script files in the project | Edit Lua in the DevKit; Build installs it as a UE4SS mod beside the pak |
| B. See what happened | Show UE4SS.log errors in the DevKit |
| C. Templates | Ready-made pieces: keybind, menu entry, spawn a mob, give an item |
| D. Events from the map | "When the player enters this marker, run this" |

A and B are straightforward. D is unknown: it needs a game function to hook.
There are crash dumps in the UE4SS folder, cause not looked into. Sort that out before others rely on scripting.
An injected loader can upset antivirus; say so.

## 4. Smart auto completion

The raw material is good. The object dump lists about 1,500 classes, 2,700 functions and 8,100 properties of the
game's own code (`/Script/Dungeons`), with each function's parameters.

| Step | What you get | Difficulty |
|---|---|---|
| A. Type file | Turn the dump into Lua type annotations; completion works in VS Code | Moderate. UE4SS may be able to generate much of this itself (check first) |
| B. UE4SS's own API | Completion for FindFirstOf, RegisterHook and the rest | Low |
| C. Dungeons names | Complete mob, item, enchantment and marker names inside quotes | Moderate: we already read most of these |
| D. Confidence notes | Mark each entry "seen working", "in the dump only" or "crashes" | Ongoing |
| E. Editor in the DevKit | Completion without leaving the kit | Moderate to hard |

Start with VS Code (A to C). It gives the smart part without building a code editor.
The dump comes from the game, so each user should generate their own; don't ship it or files made from it
without deciding that on purpose.

## 5. New maps

Needs 2C, plus a way to add a mission to the game's map screen (unknown).

## Suggested order

1. Finish 0.1.
2. The remaining unknowns, as small tests: what makes a layout crash, and a script reacting to a map marker (3D).
3. Whole-map canvas (2A, 2B).
4. Script files and log (3A, 3B), then completion (4A to 4C).
5. Whatever the two tests showed is possible.
