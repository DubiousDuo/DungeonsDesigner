"""Where each tile of a mission goes when they are joined door to door, for the whole-map view.

Only the way through (the level's "stretches"). A side area ("dungeon") is a map of its own, named
"mission#area". Where the game would pick
a tile at random, or has several doors to go on by, the first is shown that does not build over another tile.

Tiles are turned in quarters, clockwise from above, so that each one's way in faces the last one's way out, and
only by the turns the level allows ("rotations": [90] is three of our quarters; seen in Arch Haven in game).
"""
import base64
import zlib

import missions

FACING = {"north": "south", "south": "north", "west": "east", "east": "west"}
SIDES = ("north", "east", "south", "west")                  # clockwise
TOUCHING = 64                                               # columns two tiles may share where they meet
TRIES = 4000                                                # tiles tried before giving up on a clean fit


def turned(tile, quarters):
    """The tile's size and doors after that many quarter turns. Its blocks are turned by the viewer."""
    (width, height, depth), doors = tile["size"], tile.get("doors", [])
    for _ in range(quarters % 4):
        doors = [{**d, "pos": [depth - d["pos"][2] - d["size"][2], d["pos"][1], d["pos"][0]],
                  "size": [d["size"][2], d["size"][1], d["size"][0]]} for d in doors]
        width, depth = depth, width
    return {**tile, "size": [width, height, depth], "doors": doors}


def gaps(tile, door):
    """How far a door is from each edge of its tile."""
    (x, _, z), (sx, _, sz) = door["pos"], tile["size"]
    return {"north": z, "south": sz - z - door["size"][2], "west": x, "east": sx - x - door["size"][0]}


def side(tile, door):
    """Which edge of its tile a door is on."""
    found = gaps(tile, door)
    return min(found, key=found.get)


def options(tile, rule, arriving, any_turn=False):
    """Ways through a tile, best first, as (quarters, entry door number, exit door number or None).

    arriving: the side the way in should be on, or None for the first tile.
    """
    doors = tile.get("doors", [])
    open_ = [n for n, d in enumerate(doors) if "travel" not in (d.get("name"), rule.get("travel"))]
    # a door far from every edge is a way into somewhere else, not to the next tile
    open_ = [n for n in open_ if min(gaps(tile, doors[n]).values()) <= 2] or open_
    through = [n for n in open_ if "deadend" not in (doors[n].get("tags") or "")]

    def named(*names):
        return next((n for name in names if name for n, d in enumerate(doors) if d.get("name") == name), None)

    fixed = rule.get("rotations")
    fixed = [] if fixed is None else fixed if isinstance(fixed, list) else [fixed]
    quarters = [-r // 90 % 4 for r in fixed] or [0, 1, 2, 3]
    enter, leave = named(rule.get("entry-door"), "enter"), named(rule.get("exit-door"), "exit")

    found = []
    if arriving is None:
        entries = [(quarters[0], enter)] + [(q, enter) for q in quarters[1:]]
    else:
        ways_in = [enter] if enter is not None else through + [n for n in open_ if n not in through]
        entries = [((SIDES.index(arriving) - SIDES.index(side(tile, doors[n]))) % 4, n) for n in ways_in]
        entries = [e for e in entries if any_turn or e[0] in quarters]
    for quarter, entry in entries:
        if leave is not None and leave != entry:
            out = [leave]
        else:
            out = [n for n in through if n != entry]
        if not out:                 # straight on if it can be, so the way does not double back
            ahead = entry is not None and FACING[side(tile, doors[entry])]
            out = sorted((n for n in open_ if n != entry), key=lambda n: side(tile, doors[n]) != ahead)
        found += [(quarter, entry, n) for n in out] or [(quarter, entry, None)]
    return found


def footprint(tile, quarters):
    """The columns a tile has blocks in after turning: for each z, the x's as bits."""
    sx, sy, sz = tile["size"]
    if not tile.get("blocks"):
        return [0] * (sx if quarters % 2 else sz)
    raw = zlib.decompress(base64.b64decode(tile["blocks"]))
    count = sx * sy * sz
    wide = len(raw) == count * 2 + (count + 1) // 2
    used = [[False] * sx for _ in range(sz)]
    for z in range(sz):
        for x in range(sx):
            start, step = z * sx + x, sx * sz
            if wide:
                used[z][x] = any(raw[start * 2:count * 2:step * 2]) or any(raw[start * 2 + 1:count * 2:step * 2])
            else:
                used[z][x] = any(raw[start:count:step])
    for _ in range(quarters % 4):
        used = [list(column)[::-1] for column in zip(*used)]
    return [sum(1 << x for x, on in enumerate(row) if on) for row in used]


def shared(a, b):
    """How many columns two placed tiles both fill, if their heights meet."""
    (ap, asize, arows), (bp, bsize, brows) = a, b
    if min(ap[1] + asize[1], bp[1] + bsize[1]) <= max(ap[1], bp[1]):
        return 0
    if ap[0] + asize[0] <= bp[0] or bp[0] + bsize[0] <= ap[0]:
        return 0
    shift, total = bp[0] - ap[0], 0
    for z in range(max(ap[2], bp[2]), min(ap[2] + asize[2], bp[2] + bsize[2])):
        other = brows[z - bp[2]]
        total += bin(arows[z - ap[2]] & (other << shift if shift >= 0 else other >> -shift)).count("1")
    return total


def beyond(tile, origin, door, next_tile, entry):
    """Where next_tile starts so that its door "entry" meets this tile's "door"."""
    way = side(tile, door)
    place = [0, origin[1] + door["pos"][1] - entry["pos"][1], 0]
    for axis, low, high in ((0, "west", "east"), (2, "north", "south")):
        if way == high:                 # one past the door, along the way out
            place[axis] = origin[axis] + door["pos"][axis] + door["size"][axis] - entry["pos"][axis]
        elif way == low:
            place[axis] = origin[axis] + door["pos"][axis] - entry["pos"][axis] - entry["size"][axis]
        else:                           # across it: the middles of the two doors line up
            place[axis] = origin[axis] + door["pos"][axis] - entry["pos"][axis] + (door["size"][axis] - entry["size"][axis]) // 2
    return place


def areas(game, name):
    """The side areas of a mission that are more than one tile long, as map names."""
    try:
        level = game.read(missions.path(game, name))
    except Exception:
        return []                                           # already reported where the levels are first read
    return [f"{name}#{d['id']}" for d in level.get("dungeons", []) if len(d.get("stretches", [])) > 1]


def chain(game, name):
    level = game.read(missions.path(game, name))
    area = name.partition("#")[2]
    way = next((d for d in level.get("dungeons", []) if d.get("id") == area), None) if area else level
    if way is None:
        raise ValueError(f"no side area called {area}")
    by_lower = {group.lower(): group for group in game.groups}
    tiles = {}                                              # tile id -> (group, tile)
    for used in level.get("object-groups", []):
        group = by_lower.get(used.lower().removesuffix("/objectgroup"))
        if group:
            for tile in game.read(game.groups[group])["objects"]:
                tiles.setdefault(tile["id"], (group, tile))
    rules = {t["id"]: t for t in level.get("tiles", [])}
    def named(entry):                                       # a tile is listed by name, or with more about it
        return entry if isinstance(entry, str) else entry.get("id")

    grouped = {g["id"]: [named(t) for t in g["tiles"]] for g in level.get("tile-groups", [])}

    wanted, notes = [], []                                  # (label, tile id)
    for number, stretch in enumerate(way.get("stretches", [])):
        choices = [named(t) for t in stretch.get("tiles", [])]
        for group in stretch.get("tile-groups", []):
            choices += grouped.get(group, [])
        choices = [c for c in choices if c in tiles]
        label = stretch.get("id") or f"section {number + 1}"
        if not choices:
            notes.append(f"{label}: no tile found")
            continue
        length = stretch.get("length", 1)
        length = length[0] if isinstance(length, list) else length
        if len(choices) > 1:
            notes.append(f"{label}: the game picks from {len(choices)} tiles")
        # the stretch's usual pick first, the others if that one does not fit
        for i in range(max(1, int(length))):
            first = i % len(choices)
            wanted.append((label, choices[first:] + choices[:first]))

    prints = {}                                             # (tile id, quarters) -> footprint

    def places(number, before, any_turn):
        """Every way to put down part "number" after "before": (overlap-free needed to know, record, next before)."""
        label, choices = wanted[number]
        arriving = before and FACING[side(before[0], before[2])]
        for tile_id in choices:
            group, native = tiles[tile_id]
            for quarter, entry, leave in options(native, rules.get(tile_id, {}), arriving, any_turn):
                if before and entry is None:
                    continue
                tile = turned(native, quarter)
                origin = (beyond(before[0], before[1], before[2], tile, tile["doors"][entry]) if before
                          else [0, 0, 0])
                if (tile_id, quarter) not in prints:
                    prints[tile_id, quarter] = footprint(native, quarter)
                record = {"group": group, "id": tile_id, "label": label, "pos": origin, "size": tile["size"],
                          "turn": quarter}
                on = None if leave is None else (tile, origin, tile["doors"][leave])
                yield (origin, tile["size"], prints[tile_id, quarter]), record, on

    tries, best = 0, []

    def fit(number, before, down, any_turn):                # down: [(shape, record)] so far
        nonlocal tries, best
        if len(down) > len(best):
            best = list(down)
        if number == len(wanted):
            return True
        for shape, record, on in places(number, before, any_turn):
            tries += 1
            if tries > TRIES:
                return False
            if any(shared(shape, other) > TOUCHING for other, _ in down):
                continue
            if on is None and number + 1 < len(wanted):
                continue
            down.append((shape, record))
            if fit(number + 1, on, down, any_turn):
                return True
            down.pop()
        return False

    def clean(any_turn):
        nonlocal tries
        tries = 0
        return fit(0, None, [], any_turn)

    # first with only the turns the level allows; if that cannot be laid out, with any turn
    if not clean(False) and not clean(True):
        # no clean fit found: go straight through, taking whatever covers least at each step
        down, before = [], None
        for number in range(len(wanted)):
            found = list(places(number, before, False)) or list(places(number, before, True))
            if not found:
                label, choices = wanted[number]
                notes.append(f"{label} ({choices[0]}): no door to join by; the view stops before it")
                break
            shape, record, before = min(found, key=lambda f: (f[2] is None and number + 1 < len(wanted),
                                                              sum(shared(f[0], other) for other, _ in down)))
            down.append((shape, record))
            if not before:
                if number + 1 < len(wanted):
                    notes.append(f"{record['label']} ({record['id']}): no way on; the view stops here")
                break
        best = down
        over = sum(1 for n, (a, _) in enumerate(best) if any(shared(a, b) > TOUCHING for b, _ in best[:n]))
        if over:
            notes.insert(0, f"{over} tiles lie over others")
    placed = [record for _, record in best]

    low = [min(p["pos"][i] for p in placed) for i in range(3)] if placed else [0, 0, 0]
    for piece in placed:
        piece["pos"] = [piece["pos"][i] - low[i] for i in range(3)]
    size = [max((p["pos"][i] + p["size"][i] for p in placed), default=0) for i in range(3)]
    return {"name": name, "tiles": placed, "size": size, "notes": notes}
