"""Maps made from nothing. Each is a folder in Projects/Maps with a level file, a tile file and its name, laid out as
the game's own are. The folder's name, "my_...", is both the group and the tile's id, so it can't meet a game file.
"""
import base64
import json
import re
import zlib

AIR, STONE, GRASS, DIRT, COBBLE = 0, 1, 2, 3, 4
SIZE = (48, 32, 48)                     # the default: width (x), height, depth (z)
MIN_SIDE, MAX_SIDE, MAX_HEIGHT, MAX_BLOCKS = 16, 400, 96, 5_000_000      # what a new map may be (a game map is 374 wide)
GROUND = 10                             # the height of the floor's top block
WALL, WALL_HEIGHT = 2, 3                # how thick and high the wall round the edge is
DOOR_WIDE = 12                          # how wide the way through the wall is (it is in the middle of the east wall)
PACK = "SquidCoast"
LOOKS_LIKE = "creeperwoods"             # the mission it is to the game: names, sounds and the like
DEFAULT_SKY = "creeperwoods"            # the real level whose sky and light a new map borrows (its own id is left out)


def slug(name, taken):
    """A folder name for a map's name that nothing else has; None if the name has no letters or numbers. One in another
    script, such as Russian or Chinese, gets "my_map": the game's files are named in plain letters."""
    base = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")[:32] or ("map" if any(map(str.isalnum, name)) else "")
    if not base:
        return None
    made, number = f"my_{base}", 2
    while made in taken:
        made, number = f"my_{base}_{number}", number + 1
    return made


def _packed(raw):
    return base64.b64encode(zlib.compress(bytes(raw), 9)).decode()


def check_size(size):
    """The size as three whole numbers, or ValueError saying what is wrong with it."""
    try:
        sx, sy, sz = (int(v) for v in size)
    except (TypeError, ValueError):
        raise ValueError("the size must be three whole numbers")
    if not (MIN_SIDE <= sx <= MAX_SIDE and MIN_SIDE <= sz <= MAX_SIDE):
        raise ValueError(f"width and depth must be {MIN_SIDE} to {MAX_SIDE}")
    if not (MIN_SIDE <= sy <= MAX_HEIGHT):
        raise ValueError(f"height must be {MIN_SIDE} to {MAX_HEIGHT}")
    if sx * sy * sz > MAX_BLOCKS:
        raise ValueError(f"that is {sx * sy * sz:,} blocks. The limit is {MAX_BLOCKS:,}")
    return (sx, sy, sz)


def tile(tile_id, size=SIZE):
    """A flat grass floor with a low wall round it and a door in one side."""
    sx, sy, sz = size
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
        "id": tile_id, "size": [sx, sy, sz], "pos": [0, 0, 0], "tags": "", "is-leaky": False, "locked": False,
        "blocks": _packed(ids + bytes((count + 1) // 2)),   # the numbers, then half a byte of data each
        "height-plane": _packed(height), "walkable-plane": _packed(walk),
        "region-plane": _packed(region), "region-y-plane": _packed(height),
        "doors": [],
        "regions": [],
    })


def door_at(depth):
    """Where along the east wall the way through starts: in the middle."""
    return depth // 2 - DOOR_WIDE // 2


def with_door(tile):
    """The tile with a way through its wall. The game sends players back to camp from a map with no door."""
    sx, _, sz = tile["size"]
    raw = bytearray(zlib.decompress(base64.b64decode(tile["blocks"])))
    planes = {key: bytearray(zlib.decompress(base64.b64decode(tile[key])))
              for key in ("height-plane", "walkable-plane", "region-plane", "region-y-plane")}
    door_z = door_at(sz)
    for z in range(door_z, door_z + DOOR_WIDE):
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


def level(tile_id, pack=PACK):
    """The least a level needs: its look, its tiles and the order they come in."""
    return {
        "ambience-level-id": DEFAULT_SKY, "resource-packs": [pack], "object-groups": [f"{tile_id}/objectgroup"],
        "require-matching-doors": False, "stretches": [{"tiles": [tile_id]}], "objectives": [], "tiles": [],
        "props": [], "prop-groups": [], "tile-groups": [], "mob-groups": [], "dungeons": [], "challenges": [],
    }


def create(folder, name, size=SIZE, taken=()):
    """Write a new empty map under `folder` (Projects/Maps) and give its own folder."""
    size = check_size(size)
    # the player start and the door are regions like any other: they can be moved, copied, resized and deleted
    return keep(folder, name, tile("", size), [
        {"kind": "start", "pos": [size[0] // 2 - 2, GROUND + 1, size[2] // 2 - 2], "size": [5, 1, 5], "mobs": []},
        {"kind": "door", "pos": [size[0] - 1, GROUND + 1, door_at(size[2])], "size": [1, 1, DOOR_WIDE], "mobs": []}], taken=taken)


def keep(folder, name, piece, regions, pack=PACK, about=None, taken=()):
    """Write a map of one piece under `folder`, with block pictures from `pack`, and give its own folder."""
    name = " ".join(str(name).split())[:40]
    made = slug(name, {p.name for p in folder.iterdir()} | set(taken) if folder.is_dir() else set(taken))
    if not made:
        raise ValueError("the name needs letters or numbers")
    home = folder / made
    home.mkdir(parents=True)
    (home / "objectgroup.json").write_text(json.dumps({"objects": [{**piece, "id": made}]}), encoding="utf-8")
    (home / "level.json").write_text(json.dumps(level(made, pack), indent=2), encoding="utf-8")
    (home / "map.json").write_text(json.dumps({"name": name, **(about or {})}), encoding="utf-8")
    (home / "regions.json").write_text(json.dumps(regions, indent=2), encoding="utf-8")
    return home
