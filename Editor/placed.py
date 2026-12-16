"""What the game puts into a mission map while you play, read from the level files: chests, levers, gates, doors.

A level file names a blueprint and a marked spot ("*.tile.region") or a door. Nothing of this is in the map itself,
so it is only shown: it cannot be picked or moved. Loot spots get a wooden chest to mark them; which chest the game
puts there, and whether it puts one at all, is decided while playing. Which way anything faces is a guess.
"""
from fnmatch import fnmatchcase

CHEST = "Decor/Prefabs/RewardChest/BP_WoodenChest_Reward"
SIMPLE = ("StaticMeshComponent", "SkeletalMeshComponent")
# blueprint name -> what to call it. "Deluxe" wears the diamond chest texture.
CHESTS = (("WoodenChest", "wooden chest"), ("FancyChest", "fancy chest"), ("DeluxeChest", "diamond / obsidian chest"),
          ("GoldChest_Small", "small gold chest"), ("GoldChest_Rare", "rare gold chest"),
          ("EmeraldChest", "emerald chest"))


def chest_name(blueprint):
    return next((name for part, name in CHESTS if part.lower() in blueprint.lower()), None)


def labels(parts):
    """One label over each chest among the parts: {"actor", "name", "at"}."""
    boxes = {}
    for part in parts:
        if part.get("chest") and part.get("positions"):
            key = part["chest"], part.get("actor"), part.get("spot")
            box = boxes.setdefault(key, [[1e9, -1e9] for _ in range(3)])
            for axis, (low, high) in enumerate(box):
                values = part["positions"][axis::3]
                box[axis] = [min(low, *values), max(high, *values)]
    return [{"actor": actor, "name": name, "low": [b[0] for b in box], "size": [b[1] - b[0] for b in box]}
            for (name, actor, _), box in boxes.items()]


def rules(level):
    """Every (blueprint, kind of spot, name pattern) the level file asks for."""
    found = []

    def walk(value):
        if isinstance(value, list):
            for one in value:
                walk(one)
        if not isinstance(value, dict):
            return
        asset = value.get("trigger-object") or value.get("object")
        if isinstance(asset, str) and asset.startswith("Decor/"):
            trigger = value.get("trigger") or (value.get("arena") or {}).get("trigger")
            if value.get("trigger-object"):
                found.extend((asset, "region", p) for p in _list(trigger))
            else:
                for key in ("region", "regions", "locations"):
                    found.extend((asset, "region", p) for p in _list(value.get(key)))
                found.extend((asset, "door", p) for p in _list(value.get("door")))
        for one in value.values():
            walk(one)

    walk(level)
    return list(dict.fromkeys(found))


def _list(value):
    return [v for v in (value if isinstance(value, list) else [value]) if isinstance(v, str)]


def _matches(pattern, tile_id, name):
    """"stretch.tile.name", "tile.name" or just "name"."""
    parts = pattern.lower().split(".")
    return fnmatchcase(name.lower(), parts[-1]) and (len(parts) < 2 or fnmatchcase(tile_id.lower(), parts[-2]))


def spots(level, tile_id, tile):
    """(blueprint, position, size) for everything the level puts in this tile."""
    out, filled = [], set()
    for asset, kind, pattern in rules(level):
        for n, area in enumerate(tile.get("regions" if kind == "region" else "doors", [])):
            name = area.get("name") or area.get("tags") or ""
            if name and _matches(pattern, tile_id, name) and (kind, n, asset) not in filled:
                filled.add((kind, n, asset))
                out.append((asset, area["pos"], area["size"]))
    reward = {n for kind, n, asset in filled if kind == "region" and "Chest" in asset}
    out.extend((CHEST, area["pos"], area["size"]) for n, area in enumerate(tile.get("regions", []))
               if area.get("type") == "loot" and n not in reward)
    return out


def blueprint(library, asset, lock, hidden=False, stand=False):
    """The model parts of a blueprint, around its own middle. Its parents supply what it does not change."""
    parts, seen, path = [], set(), "/Game/" + asset
    with lock:
        for _ in range(5):
            package = library.package(path)
            if not package:
                break
            numbers = [n for n, e in enumerate(package.exports, 1)
                       if package.ref_name(e["class"]) in SIMPLE and e["name"] not in seen]
            seen.update(package.exports[n - 1]["name"] for n in numbers)
            parts += library.scene(asset.rsplit("/", 1)[1], world=package, numbers=set(numbers), hidden=hidden, stand=stand)
            default = next((e for e in package.exports if e["name"].startswith("Default__")), None)
            above = default and default["template"]
            path = package.package_of(above) if above and above < 0 else None
            if not path or not path.startswith("/Game/"):
                break
    if not parts and not hidden:                # a chest is kept unseen until the game brings it out
        return blueprint(library, asset, lock, True, stand)
    return parts


def moved(part, pos, size):
    """A copy of the part standing in the middle of a marked box, turned to run along its longer side."""
    xs, zs = part["positions"][0::3], part["positions"][2::3]
    turn = size[0] != size[2] and xs and (max(xs) - min(xs) > max(zs) - min(zs)) != (size[0] > size[2])
    at = (pos[0] + size[0] / 2, pos[1], pos[2] + size[2] / 2)

    def shift(points):
        out = []
        for i in range(0, len(points), 3):
            x, y, z = points[i:i + 3]
            if turn:
                x, z = -z, x
            out += (x + at[0], y + at[1], z + at[2])
        return out

    copy = {**part, "positions": shift(part["positions"]), "actor": "placed", "copy": None}
    place = part.get("place") or (part.get("motion") or {}).get("place")
    if place:                                   # three rows of a matrix, the last of each the position
        rows = [list(place[r:r + 4]) for r in (0, 4, 8)]
        if turn:
            rows = [[-v for v in rows[2]], rows[1], rows[0]]
        for row, offset in zip(rows, at):
            row[3] += offset
        flat = [v for row in rows for v in row]
        if "place" in part:
            copy["place"] = flat
        if part.get("motion"):
            copy["motion"] = {**part["motion"], "place": flat}
    return copy


def mobs(level, tile_id):
    """The kinds of mob the level may send into this tile."""
    groups = {g.get("id"): g for g in level.get("mob-groups", [])}
    holding = {g.get("id") for g in level.get("tile-groups", [])
               if any((t if isinstance(t, str) else t.get("id")) == tile_id for t in g.get("tiles", []))}
    names = []

    def add(choice):
        for entry in (choice or {}).get("only", []) + (choice or {}).get("add", []):
            key = entry if isinstance(entry, str) else entry.get("id")
            for kind in groups.get(key, {}).get("types", [{"type": key}]):
                if kind.get("max") != 0 and kind.get("type") and kind["type"] not in names:
                    names.append(kind["type"])

    def walk(value):
        if isinstance(value, list):
            for one in value:
                walk(one)
        elif isinstance(value, dict):
            listed = [t if isinstance(t, str) else t.get("id") for t in value.get("tiles", []) if isinstance(t, (str, dict))]
            if tile_id in listed or holding & set(_list(value.get("tile-groups"))):
                add(value.get("mobs") or level.get("default-mobs"))
            for one in value.values():
                walk(one)

    walk([level.get("stretches", []), level.get("dungeons", [])])
    return names
