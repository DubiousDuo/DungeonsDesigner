"""Regions made in the Designer for a map of the user's own, kept in the map's folder as regions.json.

The map's own files stay as they were made: these are added to the tile and to the level when the map is built.
"""
import copy
import json
from collections import Counter

import edits

KINDS = ("", "mobs", "fight", "finish", "start", "checkpoint", "death", "chest")     # "": not chosen yet
WITH_MOBS = ("mobs", "fight")
# the game's own words for an objective; new ones would need its text files changed
CHEST_OBJECT = "Decor/Prefabs/RewardChest/BP_WoodenChest_Reward"
TITLE, FIGHT_TEXT, FINISH_TEXT = "name_the_escape", "description_survice", "description_find_the_exit"


def load(home):
    path = home / "regions.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else []


def save(home, regions):
    fresh = home / "regions.tmp"
    fresh.write_text(json.dumps(regions, indent=2), encoding="utf-8")
    fresh.replace(home / "regions.json")


def clean(regions, size, types):
    """What the page sent, held to what the map can take. `size` is the tile's, `types` every mob there is."""
    out = []
    for region in list(regions)[:200]:
        kind = region.get("kind", "")
        if kind not in KINDS:
            raise ValueError(f"no region type called {kind}")
        extent = [max(1, min(size[i], int(region["size"][i]))) for i in range(3)]
        pos = [max(0, min(size[i] - extent[i], int(region["pos"][i]))) for i in range(3)]
        mobs = []
        for mob in region.get("mobs", [])[:12] if kind in WITH_MOBS else []:
            if mob.get("type") not in types:
                raise ValueError(f"no mob called {mob.get('type')}")
            mobs.append({"type": mob["type"], "count": max(1, min(30, int(mob.get("count", 1))))})
        out.append({"kind": kind, "pos": pos, "size": extent, "mobs": mobs})
    return out


def _named(regions):
    """Each region with the name the game will know it by."""
    seen = Counter()
    for region in regions:
        seen[region["kind"]] += 1
        yield region, f"made_{region['kind']}_{seen[region['kind']]}"


def _area(kind, name, tags, region):
    return {"type": kind, "name": name, "tags": tags, "locked": False,
            "pos": list(region["pos"]), "size": list(region["size"])}


def place(tile, regions):
    """The tile with the made regions in it."""
    areas = [dict(area) for area in tile.get("regions", [])]
    if any(region["kind"] == "start" for region in regions):
        areas = [area for area in areas if area.get("name") != "playerstart"]       # the new one replaces it
    for region, name in _named(regions):
        kind = region["kind"]
        if kind == "mobs":
            # as the game stands one mob on one spot: a marker named after it and tagged "fixed"
            each = [mob["type"] for mob in region["mobs"] for _ in range(mob["count"])]
            if each:
                spots = edits.markers(_area("spawn", "", "fixed", region), len(each))
                areas.extend({**spot, "name": mob} for mob, spot in zip(each, spots))
        elif kind == "fight" and region["mobs"]:
            areas.append(_area("spawn", name, "nodefaultspawn", region))
        elif kind == "finish":
            areas.append(_area("trigger", name, "", region))
        elif kind == "start":
            areas.append(_area("trigger", "playerstart", "playerstart", region))
        elif kind in ("checkpoint", "death"):
            areas.append(_area("trigger", kind, kind, region))
        elif kind == "chest":                   # the spot that starts the fight, and the spot the chest appears on
            areas.append(_area("trigger", f"{name}_trigger", "", region))
            # the game's own chest spots are small "trigger" regions (almost all 1 to 3 blocks wide and 1 high), not
            # the whole box and not the "loot" kind: the chest goes in the middle of the box, on its floor
            (x, y, z), (sx, _, sz) = region["pos"], region["size"]
            small = [min(2, sx), 1, min(2, sz)]
            areas.append(_area("trigger", f"{name}_reward", "",
                               {"pos": [x + (sx - small[0]) // 2, y, z + (sz - small[2]) // 2], "size": small}))
            # the fight's mobs come out of spawn spots tagged "arena" (the game's are 2 by 1 by 2); without any the
            # fight has nobody to fight and never ends
            for spot in edits.markers(_area("spawn", "", "arena", region), 4):
                spot["size"] = [min(2, region["size"][0]), 1, min(2, region["size"][2])]
                spot["pos"] = [min(spot["pos"][0], region["pos"][0] + region["size"][0] - spot["size"][0]),
                               spot["pos"][1],
                               min(spot["pos"][2], region["pos"][2] + region["size"][2] - spot["size"][2])]
                areas.append(spot)
    return {**tile, "regions": areas}


def level(document, regions):
    """The level with its mob groups and objectives: the fights in the order made, then the end points."""
    out = copy.deepcopy(document)
    out.setdefault("loctable-id", "creeperwoods")    # where the objective text above is looked up
    groups = out.setdefault("mob-groups", [])
    standing, fights, finishes, chests = [], [], [], []
    for region, name in _named(regions):
        if region["kind"] == "mobs":
            for mob in region["mobs"]:
                group = f"devkit-{mob['type']}"
                if group not in [g.get("id") for g in groups]:
                    groups.append({"id": group, "types": [{"type": mob["type"]}]})
                if group not in standing:
                    standing.append(group)
        elif region["kind"] == "fight" and region["mobs"]:
            group = f"devkit-{name}"
            groups.append({"id": group, "types": [{"type": m["type"], "weight": m["count"]} for m in region["mobs"]]})
            fights.append({"id": name, "name": TITLE, "description": FIGHT_TEXT, "displayMode": "MainObjective",
                           "killgroup": {"mobs": [sum(m["count"] for m in region["mobs"]), group],
                                         "reward": [1, "emerald"], "spawn-regions": [f"*.*.{name}"],
                                         "marker-region": f"*.*.{name}"}})
        elif region["kind"] == "chest":
            # how the game's own levels give a chest: a small fight that starts when a player steps on the trigger,
            # then a reward chest on the loot spot (compare Creeper Woods' enderman_arena)
            if "devkit-zombie" not in [g.get("id") for g in groups]:
                groups.append({"id": "devkit-zombie", "types": [{"type": "zombie"}]})
            chests.append({"id": name, "trigger": f"*.*.{name}_trigger",
                           "reward": {"region": f"*.*.{name}_reward", "object": CHEST_OBJECT},
                           "arena": {"stretch": "*", "interval": 1, "rest-interval": 0, "start-time": 1,
                                     "prespawn-mob": "", "waves": [[2, "devkit-zombie"]],
                                     "gate": {"start-unlocked": True}}})
        elif region["kind"] == "finish":
            finishes.append({"id": name, "name": TITLE, "description": FINISH_TEXT, "displayMode": "MainObjective",
                             "gauntlet": {"end-region": f"*.*.{name}", "marker-region": f"*.*.{name}"}})
    if standing:
        out["default-mobs"] = {"only": standing, "density": 1}
    out["objectives"] = out.get("objectives", []) + fights + finishes
    if chests:
        out["challenges"] = out.get("challenges", []) + chests
        # a challenge only runs in a tile whose entry in the level lists it (compare "cw_es_cave_entrance" in Creeper
        # Woods: "challenges": ["enderman_arena"]); the made map's tile has no entry until it is given one
        tiles = out.setdefault("tiles", [])
        for tile_id in [t for stretch in out.get("stretches", []) for t in stretch.get("tiles", [])]:
            entry = next((t for t in tiles if t.get("id") == tile_id), None)
            if entry is None:
                entry = {"id": tile_id}
                tiles.append(entry)
            entry["challenges"] = list(entry.get("challenges", [])) + [c["id"] for c in chests]
    return out
