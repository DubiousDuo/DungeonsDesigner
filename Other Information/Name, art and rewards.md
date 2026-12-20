# Own name, art and rewards (17 December 2026)

Both are built and installed. **Neither has been tried in the game.**

## Run it
1. Close the game, start it again. Use your **spare character**.
2. Look at Creeper Woods on the mission map.
3. Pick it and play your map to the end. Open the chest.

## What to check

| Where | Name and art | Rewards |
|---|---|---|
| Mission map | Creeper Woods is called **My Arena**, with new story text | |
| Loading screen | A drawn night-sky picture saying **MY ARENA** | |
| In the level | Objective reads **My Arena: Reach the far side** | You run clearly faster (1.5x) |
| End chest | | A **unique melee weapon** |

The speed change only happens if today's trials include one that changes player speed.

## To undo
Say "take the tests out". By hand: delete `zz_MapLook.pak` from `Paks\~mods` and the `RewardProbe` folder from
`ue4ss\Mods`. Your map stays installed.

## What I found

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

## Limits
- One map at a time.
- A borrowed trial only lasts until the game is closed, and the trials change daily.
