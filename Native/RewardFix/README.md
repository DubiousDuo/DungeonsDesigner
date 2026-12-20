# RewardFix

A small native add-on (a `.dll` that UE4SS loads) that lets a map made with Dungeons Designer pay a normal
end-of-level reward. It is only installed when you build a map with a number of its own, and it is taken out again
by "Take mod out of game".

## What it does

The game's item generator copies the level number into a settings block it reads from the level's objective ring,
and makes no item for a number it doesn't know. RewardFix shows it a number of a real mission (the one in
`CustomRealms\slots.txt`, for example `200=2`) instead, only while the generator runs for one of our maps.

How: three CPU hardware breakpoints (debug registers) on the generator's start, on the point where it has found the
settings, and on its end. **No game code is patched, no file is changed.** Before arming, it compares 8 bytes at
each of the three places with what it was made for; if the game was updated and they differ, it stays off and says so
in `Mods\RewardFix\rewardfix.log`.

## Be aware

It is a native library running inside the game's process, loaded by UE4SS. Tools like this look like malware to
some scanners because that is how all game-memory tools work. The whole source is in `fix.cpp` (one file, about
170 lines). Read it, or have a tool read it. Offline play only.

## Build

Needs Visual Studio 2022 (Desktop C++). Run `build.bat`; the output is `main.dll`.
Copy it to `Editor\gamemod\RewardFix\main.dll` for the Designer to ship.

SHA-256 of the dll shipped with this version (built 2026-12-19):
`0cc8e6724de640f44fa3fc27e08d01daf00bf8260bcfc98409f839fee2e1a664`
