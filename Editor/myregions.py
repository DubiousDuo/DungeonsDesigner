"""Regions made in the Designer for a map of the user's own, kept in the map's folder as regions.json.

The map's own files stay as they were made: these are added to the tile and to the level when the map is built.
"""
import copy
import json
from collections import Counter

import edits

KINDS = ("", "mobs", "fight", "finish", "start", "door", "checkpoint", "death")     # "": not chosen yet
WITH_MOBS = ("mobs", "fight")
# the game's own words for an objective; new ones would need its text files changed
TITLE, FIGHT_TEXT, FINISH_TEXT = "name_the_escape", "description_survice", "description_find_the_exit"


def load(home):
    path = home / "regions.json"
    found = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else []
    return [region for region in found if region.get("kind") != "chest"]      # chests are not in 0.1 (see README)


def save(home, regions):
    fresh = home / "regions.tmp"
    fresh.write_text(json.dumps(regions, indent=2), encoding="utf-8")
    fresh.replace(home / "regions.json")


def adopt(home):
    """Maps made before the player start and the door were regions of their own had them in the tile file, where they
    could only be moved. Turn them into made Player start and Exit door regions (unless the map has one already) and
    take them out of the tile file."""
    path = home / "objectgroup.json"
    document = json.loads(path.read_text(encoding="utf-8"))
    tile = document["objects"][0]
    areas, doors = tile.get("regions", []), tile.get("doors", [])
    old = [area for area in areas if area.get("name") == "playerstart"]
    if not old and not doors:
        return
    made = load(home)
    if old and not has_start(home):
        made.insert(0, {"kind": "start", "pos": list(old[0]["pos"]), "size": list(old[0]["size"]), "mobs": []})
    if doors and not has_door(home):
        made.extend({"kind": "door", "pos": list(door["pos"]), "size": list(door["size"]), "mobs": []} for door in doors)
    save(home, made)
    tile["regions"] = [area for area in areas if area.get("name") != "playerstart"]
    tile["doors"] = []
    backup = home / "objectgroup.before-player-start.json"            # kept, in case the old file is wanted
    if not backup.exists():
        backup.write_bytes(path.read_bytes())
    fresh = home / "objectgroup.tmp"
    fresh.write_text(json.dumps(document), encoding="utf-8")
    fresh.replace(path)


def has_start(home):
    return any(region["kind"] == "start" for region in load(home))


def has_door(home):
    return any(region["kind"] == "door" for region in load(home))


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
    doors = [dict(door) for door in tile.get("doors", [])]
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
        elif kind == "door":
            doors.append({"name": f"exit{len(doors)}", "pos": list(region["pos"]), "size": list(region["size"]), "tags": ""})
        elif kind in ("checkpoint", "death"):
            areas.append(_area("trigger", kind, kind, region))
    return {**tile, "regions": areas, "doors": doors}


def level(document, regions):
    """The level with its mob groups and objectives: the fights in the order made, then the end points."""
    out = copy.deepcopy(document)
    out.setdefault("loctable-id", "creeperwoods")    # where the objective text above is looked up
    groups = out.setdefault("mob-groups", [])
    standing, fights, finishes = [], [], []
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
        elif region["kind"] == "finish":
            finishes.append({"id": name, "name": TITLE, "description": FINISH_TEXT, "displayMode": "MainObjective",
                             "gauntlet": {"end-region": f"*.*.{name}", "marker-region": f"*.*.{name}"}})
    if standing:
        out["default-mobs"] = {"only": standing, "density": 1}
    out["objectives"] = out.get("objectives", []) + fights + finishes
    return out
