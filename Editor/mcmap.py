"""A piece of a Minecraft world as a Dungeons map piece: its blocks, the flat layers that tell the game where one can be,
an invisible wall round the edge, a place to start and the door every map needs.

The blocks come from mcread and mcblocks. The work is done on whole layers at a time (a layer as one long number, a
byte for each column), since going through millions of blocks one by one takes too long.
"""
import base64
import json
import re
import struct
import zlib
from collections import Counter

import mcblocks
import mymaps
from edits import SOFT

TALLEST = 125                           # the tallest of the game's own pieces
SPARE = 3                               # layers kept under the lowest ground, and left free over the highest block
LEAST = 24                              # a smaller build gets air round it
BEDROCK, WATER, LAVA = mcblocks.NUMBERS["bedrock"], mcblocks.NUMBERS["water"], mcblocks.NUMBERS["lava"]
DOUBLE_PLANT = mcblocks.NUMBERS["double_plant"]
WALL_OVER = 8                           # how far the invisible wall goes up over the top of the piece
MOST_BARRIERS = 6000                    # more stretches of barrier blocks than this are left out
DOOR_WIDE = 7                           # the game's most common width

TREE = re.compile(r"leaves|^log|^stripped_")
OPENS = re.compile(r"(_door|fence_gate)$")
ANY = bytes([0]) + bytes([1]) * 255     # 1 for everything but 0
OURS = "designer"                       # the name of a block that was placed in the Designer: what goes with it is (number, data)
BARRIER, HEAD = 15, 14                  # data that air never has: marks an invisible wall, and where the old kit starts
UP = bytes(v << 4 & 255 for v in range(256))


def _facts(state, blocks):
    """What a block becomes: number, data, 1 if it is in the way, 1 if it is ground (a tree isn't), how it was found."""
    number, data, how = (*state[1], "same") if state[0] == OURS else blocks.turn(state)
    if state[0] in ("barrier", 166):
        return 0, BARRIER, 0, 0, "same"
    if blocks.kit and state[0] in ("player_head", "player_wall_head"):
        return 0, HEAD, 0, 0, "same"
    name = mcblocks.NAMES.get(number, "")
    if OPENS.search(name) and not (name.endswith("_door") and data & 8):
        data |= 4                       # doors and gates stand open, so that one can walk through
    solid = int(bool(number) and not SOFT.search(name) and not OPENS.search(name))
    return number, data, solid, int(solid and not TREE.search(name)), how


def _tables(box, blocks):
    """The box's blocks as four strips of bytes: low and high half of the number, data, in the way; and ground."""
    facts = [_facts(state, blocks) for state in box.states]
    columns = [[f[0] & 255 for f in facts], [f[0] >> 8 for f in facts], *([f[i] for f in facts] for i in (1, 2, 3))]
    if isinstance(box.index, bytes):
        return [box.index.translate(bytes(column + [0] * (256 - len(column)))) for column in columns]
    return [bytes(map(column.__getitem__, box.index)) for column in columns]


def _layers(boxes, blocks, x0, z0, sx, sz, low, high):
    """{height: [low, high, data, in the way, ground]} for the area, from the top down, and how many columns have their
    ground at each height. Without a lowest height it stops once every column's ground is found."""
    layers, ground = {}, Counter()
    left = int.from_bytes(bytes([1]) * (sx * sz), "little")
    groups = {}
    for box in boxes:
        groups.setdefault(box.y, []).append(box)
    order = sorted(groups, reverse=True)
    for top, base in enumerate(order):
        tall = max(box.h for box in groups[base])
        if high is not None and base > high or low is not None and base + tall <= low:
            continue
        for box in groups[base]:
            xa, xb, za, zb = max(box.x, x0), min(box.x + box.w, x0 + sx), max(box.z, z0), min(box.z + box.d, z0 + sz)
            if xa >= xb or za >= zb:
                continue
            strips = _tables(box, blocks)
            for y in range(max(0, (low if low is not None else box.y) - box.y),
                           min(box.h, (high if high is not None else box.y + box.h) - box.y + 1)):
                if not any(any(strip[y * box.w * box.d:(y + 1) * box.w * box.d]) for strip in strips[:3]):
                    continue
                layer = layers.setdefault(box.y + y, [bytearray(sx * sz) for _ in range(5)])
                for z in range(za, zb):
                    at, to = (y * box.d + z - box.z) * box.w + xa - box.x, (z - z0) * sx + xa - x0
                    for strip, into in zip(strips, layer):
                        into[to:to + xb - xa] = strip[at:at + xb - xa]
        if top + 1 < len(order) and order[top + 1] + max(b.h for b in groups[order[top + 1]]) > base:
            continue                                              # the next ones overlap these: ground isn't sure yet
        for y in sorted((y for y in layers if y not in ground and y >= base), reverse=True):
            found = int.from_bytes(layers[y][4], "little") & left
            ground[y] = found.bit_count()
            left ^= found
        if low is None and not left and min(y for y, n in ground.items() if n) - SPARE >= base:
            break
    return layers, Counter({y: n for y, n in ground.items() if n})


def _span(layers, ground, area, low, high, near, notes, more_below):
    """The lowest and highest layer to keep."""
    most = min(TALLEST, mymaps.MAX_BLOCKS // area)
    top = max(layers)
    if low is None:
        low = min(layers) if not more_below else max(min(ground) - SPARE, min(layers))
    if high is None:
        high = top
    if high - low + 1 <= most:
        return low, high
    # too tall for one piece: the slice with the most ground in it, holding the wanted height if there is one
    best = max(range(low, high - most + 2),
               key=lambda y: (near is None or not low <= near <= high or y <= near - 2 and near + 6 <= y + most,
                              sum(ground.get(h, 0) for h in range(y + SPARE, y + most - 2)), -y))
    notes.append(f"It is {high - low + 1} blocks tall, and a map this wide can have {most}. Heights {best} to "
                 f"{best + most - 1} were kept. A smaller area can be taller (up to {TALLEST}).")
    return best, best + most - 1


def _marked(marks, corner, size):
    """The doors and regions an old ModKit world marks with structure blocks: those the Designer has kinds for, as its
    own regions, and the others as the game keeps them."""
    ours, others = [], []
    for mark in marks:
        kind, _, name = mark["name"].partition(":")
        if kind not in ("door", "region"):
            continue
        try:
            about = json.loads(mark["about"] or "{}")
        except ValueError:
            about = {}
        about = about if isinstance(about, dict) else {}
        pos = [at - begin for at, begin in zip(mark["pos"], corner)]
        ends = [min(limit, at + max(1, long)) for at, long, limit in zip(pos, mark["size"], size)]
        pos = [max(0, at) for at in pos]
        if any(end <= at for at, end in zip(pos, ends)):
            continue                                              # it belongs to another area
        long, tags = [end - at for at, end in zip(pos, ends)], str(about.get("tags", ""))
        words = {name, *tags.split(",")}
        found = "door" if kind == "door" else next((to for word, to in (
            ("playerstart", "start"), ("missionend", "finish"), ("checkpoint", "checkpoint"), ("death", "death")) if word in words), None)
        if found:
            ours.append({"kind": found, "pos": pos, "size": long, "mobs": []})
        else:
            others.append({"name": name, "tags": tags, "type": str(about.get("type", "trigger")), "locked": False,
                           "pos": pos, "size": long})
    return ours, others


def _barriers(at_most, data, lows, highs, area, sx):
    """The columns of barrier blocks, as the game's invisible walls: (x, y, z, height)."""
    found, seen = [], set()
    at = data.find(BARRIER)
    while at >= 0:
        if not lows[at] and not highs[at] and at not in seen:
            tall = 0
            while at + tall * area < len(data) and data[at + tall * area] == BARRIER and not lows[at + tall * area]:
                seen.add(at + tall * area)
                tall += 1
            found.append((at % area % sx, at // area, at % area // sx, tall))
            if len(found) > at_most:
                return None
        at = data.find(BARRIER, at + 1)
    return found


def _walk(stand, solid, sx, sz, start, seen):
    """Everywhere one gets to on foot from a place: up one block at a time, down as far as it goes. The cells it adds to
    `seen` are given back."""
    area = sx * sz
    queue = [start]
    seen[start] = 1
    for here in queue:
        x, z = here % area % sx, here % area // sx
        for go, fits in ((-1, x > 0), (1, x < sx - 1), (-sx, z > 0), (sx, z < sz - 1)):
            if not fits:
                continue
            there = here + go
            if solid[there]:                                      # a step up, if there's room over one's head
                there += area
                if not stand[there] or solid[here + 2 * area]:
                    continue
            elif solid[there + area]:
                continue
            else:
                while not stand[there] and there >= area and not solid[there - area]:
                    there -= area
                if not stand[there]:
                    continue
            if not seen[there]:
                seen[there] = 1
                queue.append(there)
    return queue


def _start(stand, solid, sx, sy, sz, near):
    """The cell to start in: near the wanted place if one gets around from there, else where one gets around most."""
    area, n = sx * sz, sx * sy * sz
    spots, at = [], stand.find(1)
    while 0 <= at < n:
        x, z = at % area % sx, at % area // sx
        if x % 2 and z % 2 and 3 <= x < sx - 3 and 3 <= z < sz - 3 \
                and all(stand[at + row * sx - 1:at + row * sx + 2] == b"\1\1\1" for row in (-1, 0, 1)):
            spots.append(at)
        at = stand.find(1, at + 1)
    if not spots:
        at = stand.find(1)
        return at if at >= 0 else None
    aim = near or (sx // 2, None, sz // 2)

    def away(at):
        x, y, z = at % area % sx, at // area, at % area // sx
        return (x - aim[0]) ** 2 + (z - aim[2]) ** 2 + (0 if aim[1] is None else 4 * (y - aim[1]) ** 2)
    spots.sort(key=away)
    seen, best, most = bytearray(len(stand)), None, 0
    enough = max(100, area // 20) if near else n
    for spot in spots:
        if seen[spot]:
            continue
        size = len(_walk(stand, solid, sx, sz, spot, seen))
        if size > most:
            best, most = spot, size
        if size >= enough:
            break
    return best


def _packed(raw):
    return base64.b64encode(zlib.compress(bytes(raw), 6)).decode()


def make(boxes, blocks, tile_id, first=None, last=None, low=None, high=None, near=None, marks=()):
    """The map piece for the blocks between two corners (x, z) of what mcread gave, both included. near: the (x, y, z)
    to start close to. marks: the structure blocks of a world made for the old ModKit.
    -> {"tile", "regions", "notes", "changed", "origin", "reach"}, ValueError if it can't be done."""
    notes = []
    boxes = [box for box in boxes if not all(state[0] in (0, "air") for state in box.states)]
    if not boxes:
        raise ValueError("there are no blocks there")
    whole = first is None
    if whole:
        first = min(b.x for b in boxes), min(b.z for b in boxes)
        last = max(b.x + b.w for b in boxes) - 1, max(b.z + b.d for b in boxes) - 1
    (x0, z0), sx, sz = first, last[0] - first[0] + 1, last[1] - first[1] + 1
    if sx < LEAST:
        x0, sx = x0 - (LEAST - sx) // 2, LEAST
    if sz < LEAST:
        z0, sz = z0 - (LEAST - sz) // 2, LEAST
    if max(sx, sz) > mymaps.MAX_SIDE:
        raise ValueError(f"that area is {sx} × {sz} blocks. The limit is {mymaps.MAX_SIDE} × {mymaps.MAX_SIDE}")
    if sx * sz * mymaps.MIN_SIDE > mymaps.MAX_BLOCKS:
        raise ValueError(f"that area ({sx} × {sz}) leaves no room for height. Choose a smaller one")
    if low is not None and high is not None and low > high:
        low, high = high, low
    layers, ground = _layers(boxes, blocks, x0, z0, sx, sz, low, high)
    if not layers:
        raise ValueError("there are no blocks there")
    if not ground:
        raise ValueError("there is nowhere to stand in that area")
    lowest = min(box.y for box in boxes)
    low, high = _span(layers, ground, sx * sz, low, high, near and near[1], notes, not whole)
    sy = max(mymaps.MIN_SIDE, min(high - low + 1 + SPARE, TALLEST, mymaps.MAX_BLOCKS // (sx * sz)))
    area = sx * sz
    n = area * sy
    empty = bytes(area)
    lows, highs, data, solid = (bytearray(b"".join(layers[y][i] if y in layers else empty for y in range(low, low + sy)))
                                for i in range(4))
    # where the ground was cut through, a floor closes it: nobody should fall out of a cave
    if low > lowest and not whole:
        for column in range(area):
            if not solid[column] and any(solid[column::area]):
                lows[column], highs[column], data[column], solid[column] = BEDROCK, 0, 0, 1
    barriers = _barriers(MOST_BARRIERS, data, lows, highs, area, sx) if BARRIER in data else []
    if barriers is None:
        notes.append("It has too many barrier blocks, so the invisible walls were left out.")
        barriers = []
    heads = []
    at = data.find(HEAD)
    while blocks.kit and at >= 0:
        if not lows[at] and not highs[at]:
            heads.append({"kind": "start", "pos": [at % area % sx, at // area, at % area // sx], "size": [1, 1, 1], "mobs": []})
            data[at] = 0
        at = data.find(HEAD, at + 1)
    stops = bytearray(solid)                                      # what one can't walk through
    for x, y, z, tall in barriers:
        for up in range(y, y + tall):
            data[(up * sz + z) * sx + x], stops[(up * sz + z) * sx + x] = 0, 1
    ours, others = _marked(marks, (x0, low, z0), (sx, sy, sz))
    starts = [r for r in ours if r["kind"] == "start"] or heads[:1]
    if starts:                                                    # the map says itself where one starts
        near = tuple(at + begin + long // 2 * (axis != 1) for axis, (at, begin, long) in
                     enumerate(zip(starts[0]["pos"], (x0, low, z0), starts[0]["size"])))
    # the upper half of a tall plant: up to 1.12 only the lower one knows its kind
    at = lows.find(DOUBLE_PLANT, area)
    while at >= 0:
        if data[at] == 8 and not highs[at] and lows[at - area] == DOUBLE_PLANT:
            data[at] = 8 | data[at - area] & 7
        at = lows.find(DOUBLE_PLANT, at + 1)

    # where one can stand: something solid underneath, two blocks of room, and not under water
    room = stops + bytes(3 * area)
    full, one = int.from_bytes(solid, "little"), int.from_bytes(bytes([1]) * len(room), "little")
    free = one ^ int.from_bytes(room, "little")
    wet = int.from_bytes(lows.translate(bytes(int(v == WATER) for v in range(256))), "little")
    hot = int.from_bytes(lows.translate(bytes(int(v == LAVA) for v in range(256))), "little")
    wide = int.from_bytes(highs.translate(ANY), "little")         # numbers over 255 that end like water don't count
    wet, hot, step = wet & ~wide, hot & ~wide, 8 * area
    can = (full << step) & free & (free >> step) & ~(wet & wet >> step) & ~hot
    stand = bytearray(can.to_bytes(len(room) + area, "little")[:len(room)])
    here = near and (near[0] - x0, near[1] - low, near[2] - z0)
    begin = _start(stand, room, sx, sy, sz, here)
    if begin is None:
        raise ValueError("there is nowhere to stand in that area")
    seen = bytearray(len(room))
    reached = _walk(stand, room, sx, sz, begin, seen)

    # the flat layers
    height, roof, left, bare = 0, 0, one & (1 << step) - 1, one & (1 << step) - 1
    for y in range(sy - 1, -1, -1):
        a, b = y * area, (y + 1) * area
        there = (int.from_bytes(lows[a:b].translate(ANY), "little") | int.from_bytes(highs[a:b].translate(ANY), "little")) & left
        height, left = height + there * y, left ^ there
        there = int.from_bytes(solid[a:b], "little") & bare
        roof, bare = roof + there * (y + 1), bare ^ there
    height, roof = height.to_bytes(area, "little"), roof.to_bytes(area, "little")
    walk = bytearray(area)
    for cell in reached:
        column, y = cell % area, cell // area
        if y > walk[column]:
            walk[column] = y
    region = bytes(2 if not over else 1 if not feet else 0 if feet >= over else 3 for feet, over in zip(walk, roof))
    edge = sorted({(x, z) for x in range(sx) for z in (0, sz - 1)} | {(x, z) for z in range(sz) for x in (0, sx - 1)})
    walls = b"".join(struct.pack(">4H", *one) for one in sorted(
        [(x, 1, z, sy + WALL_OVER - 1) for x, z in edge]
        + [one for one in barriers if 0 < one[0] < sx - 1 and 0 < one[2] < sz - 1]))

    if any(highs):
        ids = bytearray(2 * n)
        ids[0::2], ids[1::2] = highs, lows
    else:
        ids = lows
    if n % 2:
        data += b"\0"
    halves = (int.from_bytes(data[0::2].translate(UP), "little") | int.from_bytes(data[1::2], "little")).to_bytes((n + 1) // 2, "little")
    tile = {"id": tile_id, "size": [sx, sy, sz], "pos": [0, 0, 0], "tags": "", "is-leaky": False, "locked": False,
            "blocks": _packed(ids + halves), "height-plane": _packed(height), "walkable-plane": _packed(walk),
            "region-plane": _packed(region), "region-y-plane": _packed(height), "boundaries": _packed(walls),
            "doors": [], "regions": others}
    x, y, z = begin % area % sx, begin // area, begin % area // sx
    # the door stands on ground, as far east as there is any, near the middle
    door_x = next(x for x in range(sx - 1, -1, -1) if any(roof[x::sx]))
    middle = min((z for z in range(sz) if roof[z * sx + door_x]), key=lambda z: abs(z - sz // 2))
    door_z = max(0, min(sz - DOOR_WIDE, middle - DOOR_WIDE // 2))
    door_y = max(1, min(sy - 2, max(roof[z * sx + door_x] for z in range(door_z, door_z + DOOR_WIDE))))
    regions = starts or [
        {"kind": "start", "pos": [max(0, min(sx - 3, x - 1)), y, max(0, min(sz - 3, z - 1))], "size": [3, 1, 3], "mobs": []}]
    if not any(region["kind"] == "door" for region in ours):
        regions = regions + [
            {"kind": "door", "pos": [door_x, door_y, door_z], "size": [1, 1, DOOR_WIDE], "mobs": []}]
    regions = regions + [region for region in ours if region["kind"] != "start"]
    firm = sum(1 for over in roof if over)
    changed = {}
    for box in boxes:
        if box.y + box.h <= low or box.y >= low + sy:
            continue
        for i, count in Counter(box.index).items():
            number, _, _, _, how = _facts(box.states[i], blocks)
            if blocks.kit and box.states[i][0] == "structure_block":
                continue                                          # they mark doors and regions
            if how != "same":
                key = mcblocks.label(box.states[i]), how, mcblocks.NAMES.get(number, "").replace("_", " ") if number else ""
                changed[key] = changed.get(key, 0) + count
    return {"tile": tile, "regions": regions, "notes": notes, "origin": [x0, low, z0], "reach": round(100 * sum(map(bool, walk)) / firm),
            "changed": [{"name": name, "how": how, "to": to, "count": count}
                        for (name, how, to), count in sorted(changed.items(), key=lambda one: -one[1])]}
