"""Maps made from nothing. Each is a folder in Projects/Maps with a level file, a tile file and its name, laid out as
the game's own are. The folder's name, "my_...", is both the group and the tile's id, so it can't meet a game file.
"""
import base64
import json
import re
import zlib

AIR, STONE, GRASS, DIRT, COBBLE = 0, 1, 2, 3, 4
SIZE = (48, 32, 48)
GROUND = 10                             # the height of the floor's top block
WALL, WALL_HEIGHT = 2, 3                # how thick and high the wall round the edge is
DOOR_Z, DOOR_WIDE = 18, 12              # where the way through the wall is
PACK = "SquidCoast"
LOOKS_LIKE = "creeperwoods"             # the mission it is to the game: names, sounds and the like
DEFAULT_SKY = "creeperwoods"            # the real level whose sky and light a new map borrows (its own id is left out)


def slug(name, taken):
    """A folder name for a map's name that nothing else has; None if the name has no letters or numbers."""
    base = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")[:32]
    if not base:
        return None
    made, number = f"my_{base}", 2
    while made in taken:
        made, number = f"my_{base}_{number}", number + 1
    return made


def _packed(raw):
    return base64.b64encode(zlib.compress(bytes(raw), 9)).decode()


def tile(tile_id):
    """A flat grass floor with a low wall round it and a door in one side."""
    sx, sy, sz = SIZE
    count = sx * sy * sz
    ids, height, walk, region = bytearray(count), bytearray(sx * sz), bytearray(sx * sz), bytearray(sx * sz)
    for z in range(sz):
        for x in range(sx):
            edge = min(x, z, sx - 1 - x, sz - 1 - z) < WALL
            column = {GROUND - 2: STONE, GROUND - 1: DIRT, GROUND: GRASS}
            if edge:
                column.update({GROUND + up: COBBLE for up in range(1, WALL_HEIGHT + 1)})
            for y, block in column.items():
                ids[(y * sz + z) * sx + x] = block
            height[z * sx + x] = max(column)
            walk[z * sx + x] = 0 if edge else GROUND + 1
            region[z * sx + x] = 1 if edge else 0           # 1: outside where one can be
    return with_door({
        "id": tile_id, "size": list(SIZE), "pos": [0, 0, 0], "tags": "", "is-leaky": False, "locked": False,
        "blocks": _packed(ids + bytes((count + 1) // 2)),   # the numbers, then half a byte of data each
        "height-plane": _packed(height), "walkable-plane": _packed(walk),
        "region-plane": _packed(region), "region-y-plane": _packed(height),
        "doors": [],
        "regions": [],
    })


def with_door(tile):
    """The tile with a way through its wall. The game sends players back to camp from a map with no door."""
    sx, _, sz = tile["size"]
    raw = bytearray(zlib.decompress(base64.b64decode(tile["blocks"])))
    planes = {key: bytearray(zlib.decompress(base64.b64decode(tile[key])))
              for key in ("height-plane", "walkable-plane", "region-plane", "region-y-plane")}
    for z in range(DOOR_Z, DOOR_Z + DOOR_WIDE):
        for x in range(sx - WALL, sx):
            for up in range(1, WALL_HEIGHT + 1):
                raw[((GROUND + up) * sz + z) * sx + x] = AIR
            i = z * sx + x
            planes["height-plane"][i] = planes["region-y-plane"][i] = GROUND
            planes["walkable-plane"][i], planes["region-plane"][i] = GROUND + 1, 0
    out = {key: value for key, value in tile.items() if key != "y"}
    out.update({key: _packed(value) for key, value in planes.items()})
    out["blocks"] = _packed(raw)
    return out


def level(tile_id):
    """The least a level needs: its look, its tiles and the order they come in."""
    return {
        "ambience-level-id": DEFAULT_SKY, "resource-packs": [PACK], "object-groups": [f"{tile_id}/objectgroup"],
        "require-matching-doors": False, "stretches": [{"tiles": [tile_id]}], "objectives": [], "tiles": [],
        "props": [], "prop-groups": [], "tile-groups": [], "mob-groups": [], "dungeons": [], "challenges": [],
    }


def create(folder, name):
    """Write a new empty map under `folder` (Projects/Maps) and give its own folder."""
    name = " ".join(str(name).split())[:40]
    made = slug(name, {p.name for p in folder.iterdir()} if folder.is_dir() else set())
    if not made:
        raise ValueError("a map's name needs letters or numbers")
    home = folder / made
    home.mkdir(parents=True)
    (home / "objectgroup.json").write_text(json.dumps({"objects": [tile(made)]}), encoding="utf-8")
    (home / "level.json").write_text(json.dumps(level(made), indent=2), encoding="utf-8")
    (home / "map.json").write_text(json.dumps({"name": name}), encoding="utf-8")
    # the player start and the door are regions like any other: they can be moved, copied, resized and deleted
    (home / "regions.json").write_text(json.dumps([
        {"kind": "start", "pos": [SIZE[0] // 2 - 2, GROUND + 1, SIZE[2] // 2 - 2], "size": [5, 1, 5], "mobs": []},
        {"kind": "door", "pos": [SIZE[0] - 1, GROUND + 1, DOOR_Z], "size": [1, 1, DOOR_WIDE], "mobs": []}],
        indent=2), encoding="utf-8")
    return home
