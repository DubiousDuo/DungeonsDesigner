"""A model of each mob that a spawn spot may bring out, standing as its idle animation begins."""
import math
import re

import missions
import placed

# level files name some mobs differently from their blueprints
ALIASES = {
    "evoker": "illagerevoker", "geomancer": "illagergeomancer", "royalguard": "illagerroyalguard",
    "towerguard": "illagertowerguard", "vindicator": "illagervindicator", "vindicatorchef": "illagervindicatorchef",
    "necromancer": "skeletonnecromancer", "magmacubelarge": "magmacube", "piglinmelee": "piglinmeleevariant0",
    "piglinranged": "piglinrangedvariant0", "zombifiedpiglin": "zombifiedpiglinmeleevariant0",
    "zombifiedpiglinmelee": "zombifiedpiglinmeleevariant0", "zombifiedpiglinranged": "zombifiedpiglinrangedvariant0",
    "silverfishsmart": "silverfish", "endermitesmart": "endermite", "activesquallgolem": "alwaysactivesquallgolem",
    "wraith": "wraithreloaded",
    "blazespawnerancient": "blaze",
    "chargedcreeper": "creeper", "llamamob": "llama", "zombifiedpiglinfungusthrower": "piglinfungusthrower",
}


# a few meshes are stored far bigger than the game shows them: these are drawn this wide, in blocks
SIZES = {"tropicalslimelarge": 2.0, "tropicalslimemedium": 1.4, "tropicalslimesmall": 0.8}
BIGGEST = 12.0                    # and nothing else is drawn bigger than this, so one mob cannot hide a map


def blueprint_of(game, kind):
    """The blueprint (as a path under Content) of a mob type, or None."""
    index = game.__dict__.get("mob_blueprints")
    if index is None:
        index = game.mob_blueprints = {}
        for file in sorted(game.content.rglob("BP_*.uasset")):
            index.setdefault(file.stem[3:].lower().replace("_", ""),
                             file.relative_to(game.content).with_suffix("").as_posix())
    name = kind.lower().replace("_", "")
    tries = [name, ALIASES.get(name)]
    if name.endswith("ancient"):
        tries += [name[:-7], ALIASES.get(name[:-7])]
    if match := re.fullmatch(r"(.+)variant\d", name):
        tries += [match[1], ALIASES.get(match[1])]
    for base in filter(None, tries):
        for full in (base + "character", base + "btcharacter", base):
            if full in index:
                return index[full]
    return None


# A slime is a small core with its face on, inside a see-through shell. The shell is the mesh's biggest box.
SHELLED = ("slime", "tropicalslime")
SHELL = 1e-9                      # a part's "flow" this small marks it as a shell for the viewer: it doesn't move


def _unshell(parts):
    """The parts, with the biggest box of them all marked to be drawn see-through."""
    def boxes(part):
        return [part["indices"][i:i + 36] for i in range(0, len(part["indices"]), 36)]   # twelve triangles to a box
    def reach(found):
        at, box = found[0]["positions"], found[1]
        return sum(max(at[i * 3 + a] for i in box) - min(at[i * 3 + a] for i in box) for a in range(3))
    if not parts:
        return parts
    holder, outer = max(((part, box) for part in parts for box in boxes(part)), key=reach)
    inside = [i for box in boxes(holder) if box != outer for i in box]
    out = [{**p, "indices": inside} if p is holder else p for p in parts]
    return [p for p in out if p["indices"]] + [{**holder, "indices": list(outer), "flow": SHELL}]


def model(game, kind):
    """The parts of one mob, feet at height 0, or [] if none was found."""
    made = game.__dict__.setdefault("mob_parts", {})
    if kind not in made:
        asset = blueprint_of(game, kind)
        try:
            parts = placed.blueprint(game.library, asset, game.library_lock, stand=True) if asset else []
        except Exception:
            parts = []
        # the body only: what a mob holds is not placed in its hand here
        parts = [p for p in parts if p["name"].startswith("SK_") and not p["effect"] and p["positions"]]
        low = min((min(p["positions"][1::3]) for p in parts), default=0)
        widest = max((max(max(p["positions"][a::3]) for p in parts) - min(min(p["positions"][a::3]) for p in parts)
                      for a in range(3)), default=0) if parts else 0
        wanted = SIZES.get(kind.lower().replace("_", ""), min(widest, BIGGEST))
        scale = wanted / widest if widest else 1.0
        made[kind] = [{**p, "motion": None, "actor": "mob", "copy": None,
                       "positions": [(v - low if i % 3 == 1 else v) * scale for i, v in enumerate(p["positions"])]}
                      for p in parts]
        if kind.lower().startswith(SHELLED):
            made[kind] = _unshell(made[kind])
    return made[kind]


def _entries(wave):
    """The group names a wave asks for, either way of writing one."""
    if isinstance(wave, dict):
        return wave.get("groups", [])
    return wave[1:2] if isinstance(wave, list) else []


def spawns(game, level, tile_id, tile):
    """[{"region": number, "types": [...]}] for every spawn spot of the tile.

    A spot named after a mob gets that mob; one a fight uses, the fight's; the rest, the section's.
    """
    groups = {g.get("id"): [t.get("type") for t in g.get("types", []) if t.get("max") != 0 and t.get("type")]
              for g in level.get("mob-groups", [])}
    known = {t.lower(): t for t in missions.mob_types(game)}
    usual = placed.mobs(level, tile_id)
    regions = tile.get("regions", [])
    names = [r.get("name") or r.get("tags") or "" for r in regions]
    fights = []                                     # (the spots it mentions, its mob types)
    for key, _, holder, field in missions.fights(level):
        waves = holder[field] if field == "waves" else [holder[field]]
        types = dict.fromkeys(t for w in waves for g in _entries(w) for t in groups.get(g, [g]))
        if any(missions._touches(level, key, tile_id, n) for n in names):
            fights.append((key, list(types)))
    out = []
    for number, region in enumerate(regions):
        if region.get("type") != "spawn":
            continue
        name = (region.get("name") or "").lower()
        if name in known:
            types = [known[name]]
        else:
            mine = [t for key, t in fights if missions._touches(level, key, tile_id, names[number])]
            if not mine and "arena" in (region.get("tags") or "").lower():
                mine = [t for _, t in fights]
            types = list(dict.fromkeys(t for one in mine for t in one)) or usual
        if types:
            out.append({"region": number, "types": types})
    return out
