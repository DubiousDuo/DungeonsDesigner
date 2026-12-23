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
| Installing on another PC | Released as an .exe; needs no Python |
| New maps of your own | Works: from a flat floor, played from Custom Realms or in Creeper Woods' place |
| Gates, levers, beacons, keys, locked and exit gates, ambushes, loot, freezing water, invisible walls | Work in game (2026-12-23) |
| Ambushes after a button, several ambushes in a map, time between waves, the ice effect, reward chests | Work in game (2026-12-23) |
| The vines, water and whirlwind effects | Built, not tested in game |
| Freezing water shown in the Designer, a warning when a gate blocks the way to what opens it | Built |
| Guide in the app (`Editor\web\guide.md`) | Works. The readme is short and points to it |
| Importing maps made with the older tools (.pak or .zip) | Look at, edit and put in the game under Custom Realms ("Import a map…", 2026-12-22). The Great Hall played in the game (2026-12-23), worked; imported maps are kept out of every other built mod |
| Maps out of Minecraft worlds and building files | "From Minecraft…" (2026-12-22): Java worlds 1.2.1 to 26.4, .schem, .schematic, .litematic, .nbt, and worlds made for the old ModKit. One Minecraft map played in the game (2026-12-23), worked |

## 1. Release 0.1 (out since 2026-12-20)

0.1 is the first version other people can use. **1.0 is the full release**: everything below this section.
(0.1 was called 1.0 until 2026-12-18.)

Before the next release: try the lighter `customrealms.lua` in the game, then set `SCRIPT_UNTRIED` in `Editor\ownmap.py` to
False. Until then a build leaves a Custom Realms script that is already in the game as it is.

Not ticked off yet:
- [ ] A custom map's end gives a reward (worked with the test map; once more on the release build)
- [ ] A mob set on one spawn marker
- [ ] A swapped reward chest
- [ ] A diamond chest changed to wooden or fancy
- [ ] One full run of the release on a PC (or a fresh user account) that has never had it (2026-12-16: unpack and build
  worked on a clean laptop; not played there)

Raised on 2026-12-16 and not marked as checked since:
- `web\grade.js` follows Unreal 4.22's colour grading. If it was carried over from Unreal's own shader code, Epic's licence
  limits sharing it. The fallback is a simpler grade.
- A player without some DLC: does anything fail when its folders are missing?
- A damaged `Projects\mod.json` would probably stop the editor at start. It should say so and keep the file.
- Reading requests are not checked as strictly as changes. A small fix.
- `devkit_fire` only works in the camp.
- The Microsoft Store and Launcher copies of the game are not looked for.

Left out of 0.1: reward and modifier settings (nothing changed in the 2026-12-20 test) and the chest region (the game puts
a chest in a tile's map file; see the README).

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

**Checked 2026-12-22 (step A): UE4SS can make the type files itself.** Read from its source; the button has not been pressed yet.
- **Lua Types** writes every class, field, function, parameter and enum in the form Lua editors read. A script can start it
  (`GenerateLuaTypes()`), and a UE4SS setting (`LoadAllAssetsBeforeGeneratingCXXHeaders`) makes it load the whole game first.
  So the kit could make the files on each user's PC. This is the one to build on.
- **JMAP** holds the same, plus default values. A test turned ours into type files: 18,193 classes and structs, 30,957 functions,
  with no value type it could not read. Its load-everything step is only a checkbox in UE4SS's window, and the file is 232 MB, so it suits our own
  look-ups and extras, such as showing a default value while you type.
- **UE4SS's own functions (step B)** are in neither. UE4SS's source has a `Types.lua` for them (MIT licence, so it can be shipped with
  its notice). It is not in the copy installed in the game.
- **CXX Headers and BP SDK** are C++. They matter only if the editor also covers DLL mods, which would need a compiler as well.

Start with VS Code (A to C). It gives the smart part without building a code editor.
The dump comes from the game, so each user should generate their own; don't ship it or files made from it
without deciding that on purpose.

## 5. New maps

Built in 0.1: one-tile maps with their own diamond in a fourth realm (Custom Realms). Maps of several tiles need 2C.

## Suggested order

1. The open 0.1 checks above.
2. The remaining unknowns, as small tests: what makes a layout crash, and a script reacting to a map marker (3D).
3. Whole-map canvas (2A, 2B).
4. Script files and log (3A, 3B), then completion (4A to 4C).
5. Whatever the two tests showed is possible.

## Ideas without a place yet

Smaller editor ideas:
- Mob idle animations and held weapons
- Changing a chance chest's kind
- A wooden-looking chest that still gives an artifact

The overhaul (see `Design Doc.md`):
- Armor in three slots
- Ranged combat, stamina, mining, currencies, skill tree
- Endless Mode, the new dimension, the Ender Dragon finale
- Diamond merchant
- Quests, given from the unused `questgiver_room` in the camp: needs a door there that teleports to it (untried). Its merchant was made for Daily Trials and their screen is reported not to work when modded in, so quests need their own screen
