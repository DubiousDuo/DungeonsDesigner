"""Where each tile of a mission goes when they are joined door to door, for the whole-map view.

Only the way through (the level's "stretches"); side dungeons are places of their own. Where the game would pick
a tile at random, the first one listed is shown. Tiles are not turned.
"""
import missions

FACING = {"north": "south", "south": "north", "west": "east", "east": "west"}


def side(tile, door):
    """Which edge of its tile a door is on."""
    (x, _, z), (sx, _, sz) = door["pos"], tile["size"]
    gaps = {"north": z, "south": sz - z - door["size"][2], "west": x, "east": sx - x - door["size"][0]}
    return min(gaps, key=gaps.get)


def ways(tile, rule, arriving):
    """(the door come in by, the door gone out by). arriving: the side it should be on, or None for the first."""
    doors = [d for d in tile.get("doors", []) if "travel" not in (d.get("name"), rule.get("travel"))]
    through = [d for d in doors if "deadend" not in (d.get("tags") or "")]

    def named(*names):
        return next((d for name in names if name for d in doors if d.get("name") == name), None)

    entry = None
    if arriving:
        entry = (named(rule.get("entry-door"), "enter")
                 or next((d for d in through if side(tile, d) == arriving), None) or (through or [None])[0])
    leave = named(rule.get("exit-door"), "exit")
    if leave is None or leave is entry:
        leave = next((d for d in through if d is not entry), None)
    return entry, leave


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


def chain(game, name):
    level = game.read(missions.path(game, name))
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
    for number, stretch in enumerate(level.get("stretches", [])):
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
        wanted += [(label, choices[i % len(choices)]) for i in range(max(1, int(length)))]

    placed, before = [], None                               # before: (tile, origin, the door out)
    for label, tile_id in wanted:
        group, tile = tiles[tile_id]
        arriving = before and FACING[side(before[0], before[2])]
        entry, leave = ways(tile, rules.get(tile_id, {}), arriving)
        origin = [0, 0, 0]
        if before:
            if not entry:
                notes.append(f"{label} ({tile_id}): no door to join by; the view stops before it")
                break
            origin = beyond(before[0], before[1], before[2], tile, entry)
            if side(tile, entry) != arriving:
                notes.append(f"{label} ({tile_id}): its door faces the wrong way (the game may turn it)")
        placed.append({"group": group, "id": tile_id, "label": label, "pos": origin, "size": tile["size"]})
        if not leave:
            if len(placed) < len(wanted):
                notes.append(f"{label} ({tile_id}): no way on; the view stops here")
            break
        before = (tile, origin, leave)

    low = [min(p["pos"][i] for p in placed) for i in range(3)] if placed else [0, 0, 0]
    for piece in placed:
        piece["pos"] = [piece["pos"][i] - low[i] for i in range(3)]
    size = [max((p["pos"][i] + p["size"][i] for p in placed), default=0) for i in range(3)]
    return {"name": name, "tiles": placed, "size": size, "notes": notes}
