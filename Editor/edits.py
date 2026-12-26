"""Moving shops, chests, regions and doors in a tile, adding copies of shops and pieces from other maps, and
packing the result as a mod.

A move is kept as "where it was, where it is now". The game's files are never written: the edited level files
are built fresh from them and go into a .pak of their own.

A shop's locked plot is baked into the tile's blocks, so moving a shop moves those blocks with it, and the
ground it lands on goes back to where the shop stood.
"""
import base64
import hashlib
import json
import math
import re
import time
import shutil
import struct
import sys
import zlib
from array import array
from collections import Counter
from functools import lru_cache
from pathlib import Path

PAK_NAME = "zz_DevKitMod.pak"                 # "zz" so it wins over other mods of the same file
# one byte per column of the tile; they travel with the blocks under them
PLANES = ("height-plane", "walkable-plane", "region-plane", "region-y-plane")
HEIGHTS = ("height-plane", "region-y-plane")


def parse_json(text):
    """The game's JSON allows comments and trailing commas."""
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        keep = r'("(?:\\.|[^"\\])*")|//[^\n]*|/\*.*?\*/'
        text = re.sub(keep, lambda m: m.group(1) or "", text, flags=re.S)
        text = re.sub(r'("(?:\\.|[^"\\])*")|,(?=\s*[}\]])', lambda m: m.group(1) or "", text)
        return json.loads(text)


# ---- what can be moved -----------------------------------------------------
def movables(tile, areas):
    """Everything in the tile that can be moved, by key: "region:<number>" or "door:<number>".

    "offset" and "size" give the box that belongs to it, measured from "pos".
    """
    found = {}
    for area in areas:
        piece = area["variants"][0][0]                        # the locked plot, which is baked into the tile
        px, py, pz = piece["size"]
        turned = area["size"][0] == pz and area["size"][2] == px and px != pz
        lift = piece.get("y", 0)
        found.setdefault(f"region:{area['region']}", {
            "label": area["name"], "kind": "shop", "pos": list(area["pos"]), "offset": [0, -lift, 0],
            "blank": blank(piece),
            "size": [pz if turned else px, py, px if turned else pz]})
    for kind, entries in (("region", tile.get("regions", [])), ("door", tile.get("doors", []))):
        for number, entry in enumerate(entries):
            label = entry.get("name") or entry.get("tags") or entry.get("type") or kind
            found.setdefault(f"{kind}:{number}", {"label": label, "kind": kind, "pos": list(entry["pos"]),
                                                  "offset": [0, 0, 0], "size": list(entry["size"])})
    return found


def box(thing, pos):
    low = [pos[i] + thing["offset"][i] for i in range(3)]
    return low, [low[i] + thing["size"][i] for i in range(3)]


def overlapping(a, b):
    return all(a[0][i] < b[1][i] and b[0][i] < a[1][i] for i in range(3))


def blank(piece):
    """Whether a piece has no blocks of its own, such as a chest that is only a 3D object."""
    n = piece["size"][0] * piece["size"][1] * piece["size"][2]
    raw = unpack(piece["blocks"])
    return not any(raw[: n * 2 if len(raw) == n * 2 + (n + 1) // 2 else n])


# ---- turning a piece -------------------------------------------------------
# Quarter turns are clockwise seen from above (x east, z south): north, east, south, west. A turned piece is
# named "piece:<group>/<id>#<quarters>". Some kinds of block keep which way they face in their data.
FACING = {2: 5, 5: 3, 3: 4, 4: 2}             # north, east, south, west are 2, 5, 3, 4
POINTING = {1: 3, 3: 2, 2: 4, 4: 1}           # east, south, west, north are 1, 3, 2, 4
SIDE_BY_SIDE = ("ladder", "chest", "trapped_chest", "ender_chest", "furnace", "lit_furnace", "wall_sign",
                "wall_banner", "dispenser", "dropper", "hopper", "observer", "piston", "sticky_piston")
IN_ORDER = ("pumpkin", "lit_pumpkin", "carved_pumpkin", "bed", "cocoa", "tripwire_hook", "anvil")
RAIL = {0: 1, 1: 0, 2: 5, 5: 3, 3: 4, 4: 2, 6: 7, 7: 8, 8: 9, 9: 6}


def turn_value(name, value):
    """A block's data after one quarter turn."""
    if name.endswith("stairs"):
        return value & ~3 | {0: 2, 2: 1, 1: 3, 3: 0}[value & 3]
    if "trapdoor" in name or "fence_gate" in name or name in IN_ORDER or "repeater" in name or "comparator" in name:
        return value & ~3 | (value + 1) & 3
    if name.endswith("door"):                             # the upper half only says where the hinge is
        return value if value & 8 else value & ~3 | (value + 1) & 3
    if name.startswith(("log", "stripped_")) or name in ("hay_block", "quartz_block"):   # lying east-west or north-south
        return {1: 2, 2: 1}.get(value >> 2, value >> 2) << 2 | value & 3
    if name == "vine":                                    # a bit for each side: south, west, north, east
        return (value << 1 | value >> 3) & 15
    if name in SIDE_BY_SIDE or name.endswith("_button"):
        return value & ~7 | FACING.get(value & 7, value & 7)
    if "torch" in name:
        return value & ~7 | POINTING.get(value & 7, value & 7)
    if name == "lever":
        return value & ~7 | {**POINTING, 5: 6, 6: 5, 7: 0, 0: 7}[value & 7]
    if name in ("standing_sign", "standing_banner"):
        return (value + 4) & 15
    if name == "rail":
        return RAIL.get(value, value)
    if name.endswith("_rail"):                            # these have no corners
        return value & 8 | RAIL[value & 7] if value & 7 < 6 else value
    if name == "portal":
        return {1: 2, 2: 1}.get(value, value)
    return value


def turned(piece, quarters, name_of):
    """The piece turned that many quarters: its blocks, the way they face, and its flat layers.

    name_of: a block's number -> its name.
    """
    quarters %= 4
    if not quarters:
        return piece
    px, py, pz = piece["size"]
    width, depth = (pz, px) if quarters % 2 else (px, pz)
    origin = [0] * (px * pz)                    # the column of the piece each turned column comes from
    for z in range(pz):
        for x in range(px):
            nx, nz = ((pz - 1 - z, x), (px - 1 - x, pz - 1 - z), (z, px - 1 - x))[quarters - 1]
            origin[nz * width + nx] = z * px + x
    n = px * py * pz
    raw = unpack(piece["blocks"])
    two = len(raw) == n * 2 + (n + 1) // 2
    if not two and len(raw) != n + (n + 1) // 2:
        raise ValueError(f"unfamiliar block data in {piece['id']}")
    step = 2 if two else 1
    halves = raw[n * step:]
    ids, packed, changed = bytearray(), bytearray((n + 1) // 2), {}
    for i, at in enumerate(y * px * pz + column for y in range(py) for column in origin):
        block = raw[at * step: (at + 1) * step]
        ids += block
        value = (halves[at >> 1] >> (0 if at & 1 else 4)) & 15
        number = int.from_bytes(block, "big")
        if number:
            if (number, value) not in changed:
                new = value
                for _ in range(quarters):
                    new = turn_value(name_of(number) or "", new)
                changed[number, value] = new
            value = changed[number, value]
        packed[i >> 1] |= value if i & 1 else value << 4
    out = {**piece, "size": [width, py, depth], "blocks": pack(ids + packed)}
    for name in PLANES:
        if name in piece and len(plane := unpack(piece[name])) == px * pz:
            out[name] = pack(bytes(plane[column] for column in origin))
    return out


# ---- single blocks ---------------------------------------------------------
# Kept as {"x,y,z": [number, data]}, number 0 for a block taken out. They go on top of the moves.
SOFT = re.compile(r"tallgrass|flower|sapling|torch|rail|carpet|snow_layer|vine|mushroom$|button|lever|sign|"
                  r"ladder|water|lava|reeds|wheat|carrots|potatoes|deadbush|double_plant|web|fire")


def placed_data(name, data):
    """The data a newly placed block starts with, so that it has a sensible side to face."""
    if "torch" in name:
        return 5
    if name.endswith("_button"):
        return 1
    if name in SIDE_BY_SIDE:
        return 2
    return 1 if name == "vine" else data


def set_blocks(tile, blocks, name_of=lambda number: "", level=9):
    """The tile with these blocks placed or taken out. The one passed in is left alone.

    Where the ground itself is built up or dug down, its height follows. Plants and the like don't count.
    """
    sx, sy, sz = tile["size"]
    cells = {}
    for key, (number, value) in blocks.items():
        x, y, z = map(int, key.split(","))
        if 0 <= x < sx and 0 <= y < sy and 0 <= z < sz:
            cells[x, y, z] = (number & 0xFFFF, value & 15)
    if not cells:
        return tile
    n = sx * sy * sz
    raw = unpack(tile["blocks"])
    wide = len(raw) == n * 2 + (n + 1) // 2
    if not wide and len(raw) != n + (n + 1) // 2:
        raise ValueError("unfamiliar block data")
    if not wide and any(number > 255 for number, _ in cells.values()):
        raw, wide = widened(raw[:n]) + raw[n:], True
    raw, step = bytearray(raw), 2 if wide else 1

    def solid(column, y):
        i = y * sz * sx + column
        number = int.from_bytes(raw[i * step: (i + 1) * step], "big")
        return bool(number) and not SOFT.search(name_of(number) or "")

    columns = {}
    for x, y, z in cells:
        columns.setdefault(z * sx + x, set()).add(y)
    plane = bytearray(unpack(tile["height-plane"])) if "height-plane" in tile else bytearray()
    if len(plane) != sx * sz:
        plane = bytearray()
    open_sea = [column for column in columns if plane and not plane[column]
                and not any(solid(column, y) for y in range(sy))]
    for (x, y, z), (number, value) in cells.items():
        i = (y * sz + z) * sx + x
        raw[i * step: (i + 1) * step] = number.to_bytes(step, "big")
        at = n * step + (i >> 1)
        raw[at] = raw[at] & 0xF0 | value if i & 1 else raw[at] & 0x0F | value << 4
    out = {**tile, "blocks": pack(raw, level)}
    if not plane:
        return out
    for column, ys in columns.items():
        height = plane[column]
        if not height:
            continue
        if height in ys:
            while height > 0 and not solid(column, height):
                height -= 1
        while height + 1 in ys and height + 1 < min(sy, 256) and solid(column, height + 1):
            height += 1
        plane[column] = height
    # new land where there was nothing at all: give it a height and mark it as ground to walk on
    walk = bytearray(unpack(tile["walkable-plane"])) if "walkable-plane" in tile else bytearray()
    usual = Counter(v for v in walk if v).most_common(1)
    for column in open_sea:
        top = max((y for y in columns[column] if y < 256 and solid(column, y)), default=0)
        plane[column] = top
        if top and usual and len(walk) == sx * sz:
            walk[column] = usual[0][0]
    out["height-plane"] = pack(plane)
    if open_sea and len(walk) == sx * sz:
        out["walkable-plane"] = pack(walk)
    return out


# ---- added things: a second shop, or a piece from another map --------------
# Each gets a marked area of its own. What it is made "of" is either a shop's key in this tile, or a
# "piece:<group>/<id>" source that says which other map's piece it is.
ADDABLE = ("shop", "piece", "object", "prop")


def piece_source(group, piece, turn=0):
    """What a piece from another map is, as the source of things added to a tile.

    "piece" is already turned that many quarter turns.
    """
    return {"label": piece["id"], "kind": "piece", "pos": None, "offset": [0, -piece.get("y", 0), 0],
            "size": list(piece["size"]), "blank": blank(piece), "group": group, "piece": piece, "turn": turn}


def with_copies(things, copies):
    """The things in a tile, and those added to it, keyed "copy:<number>"."""
    out = {key: thing for key, thing in things.items() if thing["kind"] != "piece"}
    for key, copy in copies.items():
        source = things.get(copy["of"])
        if source and source["kind"] in ADDABLE:
            label = source["label"] if source["kind"] == "piece" else f"{source['label']} (copy)"
            out[key] = {**{k: v for k, v in source.items() if k != "piece"}, "label": label,
                        "pos": list(copy["pos"]), "of": copy["of"]}
    return out


def ground_level(tile, x, z, width, depth):
    """The height a marked area sits at on the ground there: one above the usual top block, or None."""
    sx, _, sz = tile["size"]
    plane = unpack(tile["height-plane"]) if "height-plane" in tile else b""
    if len(plane) != sx * sz:
        return None
    heights = sorted(plane[zz * sx + xx] for zz in range(max(0, z), min(sz, z + depth))
                     for xx in range(max(0, x), min(sx, x + width)) if plane[zz * sx + xx])
    return heights[len(heights) // 2] + 1 if heights else None


def region_name(key):
    """The name of the marked area a copy gets."""
    return "devkit_" + key.split(":")[1]


@lru_cache(maxsize=4)
def nearest_first(reach):
    """Every step up to "reach" along both directions, the shortest first."""
    return sorted(((dx, dz) for dx in range(-reach, reach + 1) for dz in range(-reach, reach + 1)),
                  key=lambda d: (d[0] * d[0] + d[1] * d[1], d))


def free_spot(tile, things, moves, copies, of, start=None):
    """The nearest place to "start" (or to the shop itself) where one more of "of" fits without touching another."""
    start = start or moves.get(of, things[of]["pos"])
    if things[of]["kind"] in ("object", "prop"):              # they may touch: just beside the first
        return [min(tile["size"][0] - 1, start[0] + max(1, round(things[of]["size"][0]))), start[1], start[2]]
    boxes = [box(thing, moves.get(key, thing["pos"])) for key, thing in things.items() if thing["kind"] == "shop"]
    boxes += [box(things[copy["of"]], copy["pos"]) for copy in copies.values() if things[copy["of"]]["kind"] not in ("object", "prop")]
    reach = max(tile["size"][0], tile["size"][2])
    for dx, dz in nearest_first(reach):
        pos = [start[0] + dx, start[1], start[2] + dz]
        low, high = box(things[of], pos)
        if all(low[i] >= 0 and high[i] <= tile["size"][i] for i in range(3)) \
                and not any(overlapping((low, high), other) for other in boxes):
            return pos
    return None


def check(tile, things, moves, copies=None):
    """Why these moves and copies can't be made, or None."""
    for key, to in moves.items():
        thing = things.get(key)
        if not thing:
            return f"there is nothing called {key} in this tile"
        if thing["kind"] in ("object", "prop") and to == []:  # taken out
            continue
        if len(to) != 3 or not all(isinstance(v, int) for v in to):
            return "a position is three whole numbers"
        low, high = box(thing, to)
        if thing["kind"] != "prop" and any(low[i] < 0 or high[i] > tile["size"][i] for i in range(3)):
            return f"{thing['label']} would stick out of the map"
    shops = [(key, thing) for key, thing in things.items() if thing["kind"] == "shop"]
    for i, (key, thing) in enumerate(shops):
        for other_key, other in shops[i + 1:]:
            if key not in moves and other_key not in moves:
                continue
            now = overlapping(box(thing, moves.get(key, thing["pos"])), box(other, moves.get(other_key, other["pos"])))
            if now and not overlapping(box(thing, thing["pos"]), box(other, other["pos"])):
                return f"{thing['label']} would overlap {other['label']}"
    placed = [(thing["label"], box(thing, moves.get(key, thing["pos"]))) for key, thing in shops]
    for key, copy in (copies or {}).items():
        source = things.get(copy.get("of"))
        if not re.fullmatch(r"copy:\d+", key) or not source or source["kind"] not in ADDABLE:
            return f"only a shop, chest or piece can be added, not {copy.get('of')}"
        pos = copy.get("pos")
        if not isinstance(pos, list) or len(pos) != 3 or not all(isinstance(v, int) for v in pos):
            return "a position is three whole numbers"
        if source["kind"] in ("object", "prop"):              # nothing of the map's to run into
            continue
        low, high = box(source, pos)
        if any(low[i] < 0 or high[i] > tile["size"][i] for i in range(3)):
            return f"the added {source['label']} would stick out of the map"
        for label, other in placed:
            if overlapping((low, high), other):
                return f"the added {source['label']} would overlap {label}"
        placed.append((f"the added {source['label']}", (low, high)))
    turns = {}                              # the level file says once, for each piece, which way it faces
    for copy in (copies or {}).values():
        source = things[copy["of"]]
        if source["kind"] == "piece" and turns.setdefault(source["label"], source["turn"]) != source["turn"]:
            return f"every {source['label']} has to face the same way"
    return None


# ---- making the moves ------------------------------------------------------
def unpack(text):
    return zlib.decompress(base64.b64decode(text))


def pack(raw, level=9):
    return base64.b64encode(zlib.compress(bytes(raw), level)).decode()


HIGH, LOW = bytes(i >> 4 for i in range(256)), bytes(i & 15 for i in range(256))


def unpack_values(data, n):
    """The blocks' data, one byte each, from two to a byte with the high half first."""
    values = bytearray(len(data) * 2)
    values[0::2], values[1::2] = data.translate(HIGH), data.translate(LOW)
    del values[n:]
    return values


def pack_values(values):
    """The other way round. A camp has millions of blocks, so both work on all of them at once."""
    even, odd = values[0::2], values[1::2] + bytes(len(values) % 2)
    return (int.from_bytes(even, "big") << 4 | int.from_bytes(odd, "big")).to_bytes(len(even), "big")


def widened(ids):
    """One-byte block numbers as two bytes each, high byte first."""
    both = bytearray(len(ids) * 2)
    both[1::2] = ids
    return bytes(both)


def rearranged(values, source):
    """A copy of values where each place in "source" takes the value from the place it names."""
    out = values[:]
    for to, at in source.items():
        out[to] = values[at]
    return out


def exchange(moved):
    """moved is {destination: origin}. Add what fills the places left behind: what was at the destinations."""
    origins, destinations = set(moved.values()), set(moved)
    vacated, displaced = sorted(origins - destinations), sorted(destinations - origins)
    return {**moved, **dict(zip(vacated, displaced))}


def plane_of_piece(plane, name, tile, thing, to, taken):
    """Write one of the tile's flat layers under a piece from another map, the way the game's own tiles have it.

    Their heights are the piece's own plus the level its bottom is at; walkable is the tile's usual value.
    """
    sx = tile["size"][0]
    px, _, pz = thing["size"]
    x0, y0, z0 = box(thing, to)[0]
    own = unpack(thing["piece"][name]) if name in thing["piece"] else b""
    if name == "walkable-plane":
        usual = Counter(v for v in unpack(tile[name]) if v).most_common(1)
        own, y0 = bytes([usual[0][0] if usual else 0]) * (px * pz), 0
    if len(own) != px * pz:
        return
    for z in range(pz):
        for x in range(px):
            if (x, z) not in taken:
                continue
            value = own[z * px + x]
            if name in HEIGHTS:
                value = min(255, max(0, value + y0))
            plane[(z0 + z) * sx + x0 + x] = value


def apply(tile, things, moves, copies=None, level=9):
    """The tile with the moves made and the copies placed. The one passed in is left alone.

    level: how hard to compress the blocks; the viewer's editing wants it quick, the mod wants it small.
    """
    copies = copies or {}
    if not moves and not copies:
        return tile
    out = dict(tile)
    for name in ("regions", "doors"):
        if name in tile:
            out[name] = [dict(entry) for entry in tile[name]]
    for key, to in moves.items():
        kind, number = key.split(":")
        if kind in ("object", "prop"):                        # in a map's file, not the tile: objects.py, props.py
            continue
        out[kind + "s"][int(number)]["pos"] = list(to)
    for key, copy in copies.items():                        # a marked area of its own, like the original's
        source = things[copy["of"]]
        if source["kind"] in ("object", "prop"):
            continue
        if source["kind"] == "piece":
            area = {"type": "prop-area", "tags": "", "locked": False, "size": [source["size"][0], 1, source["size"][2]]}
        else:
            area = tile["regions"][int(copy["of"].split(":")[1])]
        out.setdefault("regions", []).append({**area, "name": region_name(key), "pos": list(copy["pos"])})

    shops = [(things[key], to) for key, to in moves.items() if things[key]["kind"] == "shop" and to != things[key]["pos"]]
    # one with no blocks of its own is only objects: copying the ground around it would dig holes
    added = [(things[copy["of"]], copy["pos"]) for copy in copies.values() if not things[copy["of"]].get("blank")]
    stamps = [(thing, to) for thing, to in added if thing["kind"] == "shop"]
    pieces = [(thing, to) for thing, to in added if thing["kind"] == "piece"]
    if not shops and not stamps and not pieces:
        return out
    sx, sy, sz = tile["size"]
    cells, columns, raised = {}, {}, {}
    for thing, to in shops:
        (x0, y0, z0), (x1, y1, z1) = box(thing, thing["pos"])
        dx, dy, dz = (to[i] - thing["pos"][i] for i in range(3))
        for z in range(z0, min(z1, sz)):
            for x in range(x0, min(x1, sx)):
                column = (z + dz) * sx + x + dx
                columns[column] = z * sx + x
                raised[column] = dy
                for y in range(y0, min(y1, sy)):
                    cells[((y + dy) * sz + z + dz) * sx + x + dx] = (y * sz + z) * sx + x

    n = sx * sy * sz
    raw = unpack(tile["blocks"])
    wide = len(raw) == n * 2 + (n + 1) // 2                   # two bytes a block, high byte first, or one
    if not wide and len(raw) != n + (n + 1) // 2:
        raise ValueError("unfamiliar block data")
    ids = array("H" if wide else "B", raw[: n * 2 if wide else n])
    data = raw[n * 2 if wide else n:]
    values = unpack_values(data, n)
    cells = exchange(cells)
    before_ids, before_values = ids, values
    ids, values = rearranged(ids, cells), rearranged(values, cells)
    # Something added takes only the room it needs: its own blocks, and the space under them. The rest of its
    # box keeps what the tile has there. (The game writes a piece's blocks as it loads and never clears any.)
    # copies of a shop take what the game has at the shop's own spot
    copied_columns, copied_heights = {}, {}
    for thing, to in stamps:
        (x0, y0, z0), (x1, y1, z1) = box(thing, thing["pos"])
        dx, dy, dz = (to[i] - thing["pos"][i] for i in range(3))
        ground = thing["pos"][1]                                # the first level above the ground
        for z in range(z0, min(z1, sz)):
            for x in range(x0, min(x1, sx)):
                column = (z + dz) * sx + x + dx
                levels = range(y0, min(y1, sy))
                top = max((y for y in levels if before_ids[(y * sz + z) * sx + x]), default=-1)
                if top >= ground or top >= 0 and not any(
                        ids[(y * sz + z + dz) * sx + x + dx] for y in range(ground + dy, sy)):
                    copied_columns[column] = z * sx + x
                    copied_heights[column] = dy
                for y in levels:
                    at, onto = (y * sz + z) * sx + x, ((y + dy) * sz + z + dz) * sx + x + dx
                    if before_ids[at] or ground <= y <= top:
                        ids[onto], values[onto] = before_ids[at], before_values[at]
                if top >= 0:                                    # a hollow in the ground comes along
                    for y in range(top + 1, ground):
                        if 0 <= y + dy < sy:
                            onto = ((y + dy) * sz + z + dz) * sx + x + dx
                            ids[onto], values[onto] = 0, 0
    # pieces from other maps bring their own blocks
    taken_by = []                                               # for each, the columns it takes over
    surface = bytearray(unpack(tile["height-plane"])) if "height-plane" in tile else bytearray()
    for thing, to in pieces:
        piece = thing["piece"]
        px, py, pz = piece["size"]
        pn = px * py * pz
        raw_piece = unpack(piece["blocks"])
        two = len(raw_piece) == pn * 2 + (pn + 1) // 2
        if not two and len(raw_piece) != pn + (pn + 1) // 2:
            raise ValueError(f"unfamiliar block data in {thing['label']}")
        own = raw_piece[: pn * 2 if two else pn]
        if two and not wide:                                    # the tile needs two bytes a block now
            ids, wide = array("H", widened(ids.tobytes())), True
        elif wide and not two:
            own = widened(own)
        own = array("H" if wide else "B", own)
        halves = raw_piece[pn * 2 if two else pn:]
        x0, y0, z0 = box(thing, to)[0]
        lift = -thing["offset"][1]                              # levels of the piece that are in the ground
        taken = set()
        for z in range(pz):
            for x in range(px):
                top = max((y for y in range(py) if own[(y * pz + z) * px + x]), default=-1)
                sunk = 0 <= top < lift - 1                  # a floor below ground level, open above
                if sunk or top >= lift or top >= 0 and not any(
                        ids[(y * sz + z0 + z) * sx + x0 + x] for y in range(y0 + lift, sy)):
                    taken.add((x, z))
                for y in range(py):
                    at, onto = (y * pz + z) * px + x, ((y0 + y) * sz + z0 + z) * sx + x0 + x
                    if own[at] or lift <= y <= top:
                        ids[onto] = own[at]
                        values[onto] = (halves[at >> 1] >> (0 if at & 1 else 4)) & 15
                if top >= 0:
                    # nothing of the tile's lies over it: its hollows are dug out, and so is the ground over a
                    # piece set a little low
                    ground_here = surface[(z0 + z) * sx + x0 + x] if len(surface) == sx * sz else 0
                    upto = min(sy - 1, max(y0 + lift - 1, min(ground_here, y0 + lift + 2)))
                    for y in range(max(0, y0 + top + 1), upto + 1):
                        onto = (y * sz + z0 + z) * sx + x0 + x
                        ids[onto], values[onto] = 0, 0
        taken_by.append((thing, to, taken))
    out["blocks"] = pack(ids.tobytes() + pack_values(values), level)

    columns = exchange(columns)
    for name in PLANES:
        if name not in tile:
            continue
        before = bytearray(unpack(tile[name]))
        if len(before) != sx * sz:
            continue
        plane = rearranged(before, columns)
        for column, at in copied_columns.items():
            plane[column] = before[at]
        for thing, to, taken in taken_by:
            plane_of_piece(plane, name, tile, thing, to, taken)
        if name in HEIGHTS:
            for column, dy in [*raised.items(), *copied_heights.items()]:
                if dy and plane[column]:
                    plane[column] = min(255, max(0, plane[column] + dy))
        out[name] = pack(plane)
    return out


def extend_level(level, tile_id, things, copies):
    """The level file with a prop group for each copy, so the game puts the copied shop's pieces there too."""
    out = dict(level)
    groups = {group["id"]: group for group in level.get("prop-groups", [])}
    added = {}                                              # new group -> the group it copies
    out["prop-groups"] = list(level.get("prop-groups", []))
    foreign = []                                            # new groups for pieces from other maps
    for key, copy in copies.items():
        source = things[copy["of"]]
        name = f"{region_name(key)}_{tile_id}"
        on = {"id": name, "on-regions": [f"*.{tile_id}.{region_name(key)}"]}
        if source["kind"] == "shop":
            out["prop-groups"].append({**groups[source["label"]], **on})
            added[name] = source["label"]
            continue
        piece = source["label"]
        out["prop-groups"].append({**on, "props": [piece]})
        foreign.append(name)
        if not any(rule["id"] == piece for rule in out.get("props", [])):
            # the game counts its degrees the other way round from our clockwise quarters (seen in game)
            out["props"] = [*out.get("props", []), {"id": piece, "rotations": [-source["turn"] % 4 * 90]}]
        listed, wanted = out.get("object-groups", []), f"{source['group'].lower()}/objectgroup"
        if not any(entry.lower() == wanted for entry in listed):
            out["object-groups"] = [*listed, wanted]
    out["stretches"] = []
    stretches = level.get("stretches", [])
    home = next((i for i, s in enumerate(stretches)
                 if any(t.split("@")[-1] == tile_id for t in s.get("tiles", []))), 0)
    for number, stretch in enumerate(stretches):
        listed = stretch.get("prop-groups", [])
        more = [name for name, source in added.items() if source in listed] + (foreign if number == home else [])
        out["stretches"].append({**stretch, "prop-groups": [*listed, *more]} if more else stretch)
    return out


# ---- the project: what has been changed, kept between runs -----------------
class Project:
    def __init__(self, path):
        self.path = Path(path)
        self.tiles = {}                         # "group/tile" -> {key: {"from": [...], "to": [...]}}
        self.missions = {}                      # level name -> {"default": choice, "parts": {key: choice}}
        self.damaged = None                     # what a file that can't be read is kept as
        if self.path.is_file():
            try:
                saved = json.loads(self.path.read_text(encoding="utf-8"))
                self.tiles, self.missions = saved.get("tiles", {}), saved.get("missions", {})
            except (ValueError, AttributeError):
                self.damaged = f"{self.path.stem} damaged {time.strftime('%Y-%m-%d %H%M%S')}.json"
                shutil.copyfile(self.path, self.path.with_name(self.damaged))

    def moves(self, group, tile_id, things):
        """The saved moves that still fit the tile: a game update may have changed it."""
        saved = self.tiles.get(f"{group}/{tile_id}", {})
        return {key: move["to"] for key, move in saved.items()
                if key in things and things[key]["pos"] == move["from"]}

    def copies(self, group, tile_id, things):
        """The saved copies whose shop is still where the game had it."""
        saved = self.tiles.get(f"{group}/{tile_id}", {})
        return {key: {"of": copy["of"], "pos": copy["to"], **({"on": copy["on"]} if copy.get("on") else {})}
                for key, copy in saved.items()
                if copy.get("of") in things and things[copy["of"]]["pos"] == copy["from"]}

    def spots(self, group, tile_id):
        """Spawn spots given one kind of mob: {"<region number>": {"mob": type, "pos": where it was}}."""
        return self.tiles.get(f"{group}/{tile_id}", {}).get("spots", {})

    def put_spot(self, group, tile_id, number, spot):
        key = f"{group}/{tile_id}"
        kept = dict(self.tiles.get(key, {}))
        spots = dict(kept.pop("spots", {}))
        if spot:
            spots[str(number)] = spot
        else:
            spots.pop(str(number), None)
        if spots:
            kept["spots"] = spots
        self.keep(key, kept)

    def chests(self, group, tile_id):
        """Chests of the map given another kind: {object key: {"kind": kind, "pos": where it was}}."""
        return self.tiles.get(f"{group}/{tile_id}", {}).get("chests", {})

    def put_chest(self, group, tile_id, key, entry):
        name = f"{group}/{tile_id}"
        kept = dict(self.tiles.get(name, {}))
        chests = dict(kept.pop("chests", {}))
        if entry:
            chests[key] = entry
        else:
            chests.pop(key, None)
        if chests:
            kept["chests"] = chests
        self.keep(name, kept)

    def blocks(self, group, tile_id):
        return self.tiles.get(f"{group}/{tile_id}", {}).get("blocks", {})

    def put_blocks(self, group, tile_id, blocks):
        """Change only the single blocks of a tile."""
        key = f"{group}/{tile_id}"
        kept = {name: entry for name, entry in self.tiles.get(key, {}).items() if name != "blocks"}
        if blocks:
            kept["blocks"] = blocks
        self.keep(key, kept)

    def set(self, group, tile_id, things, moves, copies=None, blocks=None):
        kept = {key: {"from": things[key]["pos"], "to": list(to)}
                for key, to in moves.items() if list(to) != things[key]["pos"]}
        for key, copy in (copies or {}).items():
            kept[key] = {"of": copy["of"], "from": things[copy["of"]]["pos"], "to": list(copy["pos"])}
            if copy.get("on"):                                # made with another copy, and goes where it goes
                kept[key]["on"] = copy["on"]
        if blocks:
            kept["blocks"] = blocks
        if spots := self.spots(group, tile_id):
            kept["spots"] = spots
        if chests := self.chests(group, tile_id):
            kept["chests"] = chests
        self.keep(f"{group}/{tile_id}", kept)

    def backup(self):
        """Keep a copy of the project file as it is now, beside it, and give its name."""
        name = f"{self.path.stem}.before-reset-{time.strftime('%Y%m%d-%H%M%S')}.json"
        if self.path.is_file():
            shutil.copyfile(self.path, self.path.with_name(name))
        return f"Projects/{name}"

    def keep(self, key, kept):
        if kept:
            self.tiles[key] = kept
        else:
            self.tiles.pop(key, None)
        self.write()

    def put_mission(self, name, key, choice):
        """Set the mobs of one section, one fight ("wave:...") or the mission as a whole ("default").

        None gives the game's back.
        """
        mission = self.missions.get(name, {})
        box = "waves" if key.startswith("wave:") else "rewards" if key.startswith("reward:") else "parts"
        holder = mission if key == "default" else mission.setdefault(box, {})
        if choice:
            holder[key] = choice
        else:
            holder.pop(key, None)
        if key != "default" and not holder:
            mission.pop(box)
        if mission:
            self.missions[name] = mission
        else:
            self.missions.pop(name, None)
        self.write()

    def write(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fresh = self.path.with_suffix(".tmp")
        kept = {"tiles": self.tiles, **({"missions": self.missions} if self.missions else {})}
        fresh.write_text(json.dumps(kept, indent=2), encoding="utf-8")
        swap_in(fresh, self.path)


def wide(region):
    """Whether a spawn region is an area, not a marker for one mob."""
    return max(region["size"][0], region["size"][2]) > 2


def markers(region, count):
    """One-block markers spread through a spawn area, as the game marks where a single mob stands."""
    (x, y, z), (sx, _, sz) = region["pos"], region["size"]
    across = math.ceil(math.sqrt(count))
    rows = math.ceil(count / across)
    return [{**region, "size": [1, 1, 1],
             "pos": [x + int((n % across + 0.5) * sx / across), y, z + int((n // across + 0.5) * sz / rows)]}
            for n in range(count)]


def spotted(tile, spots):
    """The tile with its chosen mobs on the spawn spots: each named after the mob and tagged "fixed".

    A wide area named like that would be filled with the mob, so it becomes one-block markers, as many
    as were asked for.
    """
    if not spots:
        return tile
    regions = list(tile.get("regions", []))
    for number, spot in spots.items():
        n = int(number)
        if n < len(regions) and regions[n].get("type") == "spawn":
            named = {**regions[n], "name": spot["mob"], "tags": "fixed"}
            if wide(regions[n]):
                named, *more = markers(named, spot.get("count", 1))
                regions.extend(more)                # after the rest, so the others keep their numbers
            regions[n] = named
    return {**tile, "regions": regions}


# ---- the mod file ----------------------------------------------------------
def swap_in(fresh, path):
    """Put a file just written in the place of the old one. A virus scanner or a backup that is reading the old one
    makes Windows refuse for a moment, so it is tried again for a second."""
    until = time.monotonic() + 1.2
    while time.monotonic() < until:
        try:
            return fresh.replace(path)
        except PermissionError:
            time.sleep(0.015)
    return fresh.replace(path)


def write_pak(path, files):
    """An uncompressed, unencrypted version 3 .pak, the kind Dungeons loads from its ~mods folder.

    files: {"Dungeons/Content/...": bytes}
    """
    def text(value):
        raw = value.encode("utf-8") + b"\0"
        return struct.pack("<i", len(raw)) + raw

    def record(offset, content):
        # offset, size, size unpacked, compression, hash, encrypted, compression block size
        return struct.pack("<qqqi20sBI", offset, len(content), len(content), 0, hashlib.sha1(content).digest(), 0, 0)

    body, index = bytearray(), bytearray(text("../../../") + struct.pack("<i", len(files)))
    for name, content in files.items():
        index += text(name) + record(len(body), content)
        body += record(0, content) + content
    footer = struct.pack("<IiQQ20s", 0x5A6F12E1, 3, len(body), len(index), hashlib.sha1(index).digest())
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    fresh = Path(path).with_suffix(".tmp")
    fresh.write_bytes(bytes(body + index) + footer)
    swap_in(fresh, path)


def find_mods_folder():
    """The ~mods folder of a Steam copy of the game, or None."""
    steams = [Path(r"C:\Steam"), Path(r"C:\Program Files (x86)\Steam"), Path(r"C:\Program Files\Steam")]
    for steam in list(steams):
        listed = steam / "steamapps" / "libraryfolders.vdf"
        if listed.is_file():
            found = re.findall(r'"path"\s+"([^"]+)"', listed.read_text(encoding="utf-8", errors="replace"))
            steams += [Path(p.replace("\\\\", "\\")) for p in found]
    for steam in steams:
        paks = steam / "steamapps" / "common" / "MinecraftDungeons" / "Dungeons" / "Content" / "Paks"
        if paks.is_dir():
            return paks / "~mods"
    return None


if __name__ == "__main__":                      # a quick check of the parts that need no game files
    assert exchange({3: 0, 4: 1}) == {3: 0, 4: 1, 0: 3, 1: 4}
    assert unpack_values(bytes([0x12, 0x30]), 3) == bytes([1, 2, 3]) and pack_values(bytearray([1, 2, 3])) == bytes([0x12, 0x30])
    assert pack_values(bytearray([15, 0, 0, 15])) == bytes([0xF0, 0x0F]) and widened(bytes([7, 8])) == bytes([0, 7, 0, 8])
    assert exchange({1: 0, 2: 1}) == {1: 0, 2: 1, 0: 2}
    assert rearranged(list("abcde"), exchange({1: 0, 2: 1})) == list("cabde")

    # a two-block shop in a strip of eight, copied three along: its blocks and planes repeat, the rest stays
    shop = {"label": "stall", "kind": "shop", "pos": [0, 0, 0], "offset": [0, 0, 0], "size": [2, 1, 1]}
    strip = {"size": [8, 1, 1], "blocks": pack(bytes([1, 2, 0, 0, 0, 3, 0, 0]) + bytes([0x12, 0, 0x30, 0])),
             "walkable-plane": pack(bytes([5, 6, 0, 0, 0, 7, 0, 0])),
             "regions": [{"type": "prop-area", "name": "stall", "pos": [0, 0, 0], "size": [2, 1, 1]}]}
    things, copies = {"region:0": shop}, {"copy:1": {"of": "region:0", "pos": [3, 0, 0]}}
    assert check(strip, things, {}, copies) is None
    assert "overlap" in check(strip, things, {}, {"copy:1": {"of": "region:0", "pos": [1, 0, 0]}})
    made = apply(strip, things, {}, copies)
    assert unpack(made["blocks"]) == bytes([1, 2, 0, 1, 2, 3, 0, 0]) + bytes([0x12, 0x01, 0x20, 0])
    assert unpack(made["walkable-plane"]) == bytes([5, 6, 0, 5, 6, 7, 0, 0])
    assert [r["name"] for r in made["regions"]] == ["stall", "devkit_1"] and len(strip["regions"]) == 1
    assert free_spot(strip, things, {}, {}, "region:0") == [2, 0, 0]
    level = {"prop-groups": [{"id": "stall", "on-regions": ["*.*.stall"], "props": ["a"]}],
             "stretches": [{"prop-groups": ["stall"]}, {"tiles": []}]}
    more = extend_level(level, "camp", things, copies)
    assert more["prop-groups"][1] == {"id": "devkit_1_camp", "on-regions": ["*.camp.devkit_1"], "props": ["a"]}
    assert more["stretches"][0]["prop-groups"] == ["stall", "devkit_1_camp"] and len(level["prop-groups"]) == 1
    # a one-block piece from elsewhere, two blocks deep in the ground: blocks, layers and level file
    other = {"id": "rock", "size": [1, 2, 1], "y": 1, "blocks": pack(bytes([7, 8]) + bytes([0x34])),
             "height-plane": pack(bytes([1])), "walkable-plane": pack(bytes([1]))}
    ground = {"size": [4, 2, 1], "blocks": pack(bytes([1, 1, 1, 1, 0, 0, 0, 0]) + bytes(4)),
              "height-plane": pack(bytes([0, 0, 0, 0])), "walkable-plane": pack(bytes([9, 9, 9, 9]))}
    sources, placed = {"piece:G/rock": piece_source("G", other)}, {"copy:1": {"of": "piece:G/rock", "pos": [2, 1, 0]}}
    assert check(ground, sources, {}, placed) is None
    made = apply(ground, sources, {}, placed)
    assert unpack(made["blocks"]) == bytes([1, 1, 7, 1, 0, 0, 8, 0]) + bytes([0, 0x30, 0, 0x40])
    assert unpack(made["height-plane"]) == bytes([0, 0, 1, 0]) and unpack(made["walkable-plane"]) == bytes([9] * 4)
    assert made["regions"] == [{"type": "prop-area", "tags": "", "locked": False, "size": [1, 1, 1],
                                "name": "devkit_1", "pos": [2, 1, 0]}]
    more = extend_level({"object-groups": ["lobby/objectgroup"], "stretches": [{"tiles": ["camp"]}]},
                        "camp", sources, placed)
    assert more["object-groups"] == ["lobby/objectgroup", "g/objectgroup"]
    assert more["props"] == [{"id": "rock", "rotations": [0]}] and more["prop-groups"][0]["props"] == ["rock"]
    assert more["stretches"][0]["prop-groups"] == ["devkit_1_camp"]
    # where a piece has only ground and the map has something standing, the map keeps it, and its layers
    flat = {"id": "flat", "size": [2, 2, 1], "y": 1, "blocks": pack(bytes([7, 7, 8, 0]) + bytes(2)),
            "height-plane": pack(bytes([1, 1]))}
    busy = {**ground, "blocks": pack(bytes([1, 1, 1, 1, 5, 5, 5, 5]) + bytes(4))}
    made = apply(busy, {"piece:G/flat": piece_source("G", flat)}, {}, {"copy:1": {"of": "piece:G/flat", "pos": [1, 1, 0]}})
    assert unpack(made["blocks"])[:8] == bytes([1, 7, 7, 1, 5, 8, 5, 5])
    assert unpack(made["height-plane"]) == bytes([0, 1, 0, 0])
    assert "piece" not in with_copies(sources, placed)["copy:1"] and list(with_copies(sources, placed)) == ["copy:1"]
    # turning: stairs keep facing the same side of the piece, and four turns are no turn at all
    kinds = {7: "oak_stairs", 8: "stone"}.get
    pair = {"id": "pair", "size": [2, 1, 1], "blocks": pack(bytes([7, 8, 0])), "height-plane": pack(bytes([1, 2]))}
    once, twice = turned(pair, 1, kinds), turned(pair, 2, kinds)
    assert once["size"] == [1, 1, 2] and unpack(once["blocks"]) == bytes([7, 8, 0x20])
    assert unpack(twice["blocks"]) == bytes([8, 7, 0x01]) and unpack(twice["height-plane"]) == bytes([2, 1])
    again = pair
    for _ in range(4):
        again = turned(again, 1, kinds)
    assert unpack(again["blocks"]) == unpack(pair["blocks"]) and again["size"] == pair["size"]
    for name in ("oak_stairs", "trapdoor", "wooden_door", "log", "vine", "ladder", "torch", "lever", "rail",
                 "golden_rail", "standing_sign", "pumpkin", "fence_gate", "quartz_block", "portal", "stone"):
        for value in range(16):
            back = value
            for _ in range(4):
                back = turn_value(name, back)
            assert back == value, (name, value, back)
    sources = {"piece:G/rock#1": piece_source("G", turned(other, 1, kinds), 1)}
    rules = extend_level({"stretches": []}, "camp", sources, {"copy:1": {"of": "piece:G/rock#1", "pos": [2, 1, 0]}})
    assert rules["props"] == [{"id": "rock", "rotations": [270]}]
    sources["piece:G/rock"] = piece_source("G", other)
    mixed = {"copy:1": {"of": "piece:G/rock#1", "pos": [0, 1, 0]}, "copy:2": {"of": "piece:G/rock", "pos": [2, 1, 0]}}
    assert "same way" in check(ground, sources, {}, mixed)
    # single blocks: ground built up raises its height, dug out lowers it; new land in the sea can be walked on
    lawn = {"size": [3, 3, 1], "blocks": pack(bytes([1, 1, 0, 0, 0, 0, 0, 0, 0]) + bytes(5)),
            "height-plane": pack(bytes([0, 0, 0])), "walkable-plane": pack(bytes([9, 9, 0]))}
    lawn["height-plane"] = pack(bytes([0, 0, 0]))
    made = set_blocks(lawn, {"2,1,0": [4, 3]})
    assert unpack(made["blocks"])[:9] == bytes([1, 1, 0, 0, 0, 4, 0, 0, 0])
    assert unpack(made["height-plane"]) == bytes([0, 0, 1]) and unpack(made["walkable-plane"]) == bytes([9, 9, 9])
    stack = {**lawn, "height-plane": pack(bytes([0, 0, 1])), "blocks": made["blocks"]}
    assert unpack(set_blocks(stack, {"2,2,0": [4, 0]})["height-plane"])[2] == 2
    assert unpack(set_blocks(stack, {"2,1,0": [0, 0]})["height-plane"])[2] == 0
    assert set_blocks(lawn, {}) is lawn
    print("ok", file=sys.stderr)
