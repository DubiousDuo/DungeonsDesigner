"""Entrances to missions and the exits that bring you back, set in a whole Minecraft world with the Designer.

Kept in "Projects/Worlds/<world>/marks.json", one a line, so that a script in the game can read it line by line:
  kind   "entrance": here a mission starts. "exit": here you come out once that mission is finished
  look   what stands there: "lift", "gate" (entrances only), or "none" (exits only)
  level  the mission, by the game's own number for it
  at     the Minecraft block in the middle of it; what stands there stands on top of this block
  name   the mission's, for the script
"""
import json

import edits

LOOKS = {"entrance": ("lift", "gate"), "exit": ("lift", "none")}
MISSIONS = [
    (1, "Squid Coast"), (2, "Creeper Woods"), (3, "Pumpkin Pastures"), (4, "Soggy Swamp"), (5, "Redstone Mines"), (6, "Fiery Forge"),
    (7, "Desert Temple"), (9, "Highblock Halls"), (10, "Obsidian Pinnacle"), (11, "Cacti Canyon"), (42, "Creepy Crypt"), (43, "Soggy Cave"),
    (44, "Underhalls"), (45, "Arch Haven"), (46, "Lower Temple"), (47, "Mooshroom Island"), (48, "Woodland Mansion"), (49, "Spider Cave"),
    (50, "Dingy Jungle"), (51, "Overgrown Temple"), (52, "Panda Plateau"), (53, "Frosted Fjord"), (54, "Lone Fortress"), (55, "Lost Settlement"),
    (92, "Crimson Forest"), (93, "Basalt Deltas"), (94, "Warped Forest"), (95, "Soul Sand Valley"), (96, "Nether Wastes"), (97, "Nether Fortress"),
    (117, "Windswept Peaks"), (118, "Gale Sanctum"), (119, "Colossal Rampart"), (120, "Gauntlet of Gales"), (133, "Coral Rise"),
    (134, "Abyssal Monument"), (135, "Radiant Ravine"), (145, "End Wilds"), (146, "Broken Citadel"), (147, "The Stronghold")]
NUMBERS = {number for number, _ in MISSIONS}
MOST = 200


def clean(marks, floor, ceiling):
    """The marks as they are kept. ValueError with what is wrong if they can't be."""
    if not isinstance(marks, list) or len(marks) > MOST:
        raise ValueError(f"there can be up to {MOST} entrances and exits")
    out, exits = [], set()
    for mark in marks:
        kind, look, level, at = (mark.get(key) for key in ("kind", "look", "level", "at"))
        if look not in LOOKS.get(kind, ()) or level not in NUMBERS:
            raise ValueError("that is no entrance or exit")
        if not (isinstance(at, list) and len(at) == 3 and all(type(v) is int for v in at) and floor <= at[1] < ceiling):
            raise ValueError("that is no place for an entrance or exit")
        if kind == "exit":
            if level in exits:
                raise ValueError(f"{dict(MISSIONS)[level]} already has an exit")
            exits.add(level)
        out.append({"kind": kind, "look": look, "level": level, "at": at})
    return out


def load(path):
    try:
        return [{key: mark[key] for key in ("kind", "look", "level", "at")} for mark in json.loads(path.read_text(encoding="utf-8"))["marks"]]
    except FileNotFoundError:
        return []


def save(path, marks):
    lines = ",\n".join(json.dumps({**mark, "name": dict(MISSIONS)[mark["level"]]}, separators=(",", ":")) for mark in marks)
    fresh = path.with_suffix(".tmp")
    fresh.write_text('{"marks":[\n' + lines + "\n]}\n", encoding="utf-8", newline="\n")
    edits.swap_in(fresh, path)
