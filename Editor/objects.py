"""The objects a map places on top of its blocks (lamps, barrels, the map table), as things that can be edited.

Each is an actor in the map's own file. Moving, copying and removing one changes that file, which the mod ships.
A thing's key is "object:<number>", the actor's number in the file, or "object:<layer>/<number>" for one in a
layer the map is dressed with (the camp's lamp posts and candle are in its season maps). The same object in two
layers is one thing: "also" lists the other places it is, and they are changed together.
"Riders" are things standing on a thing, which go where it goes.
"""
import math
import re
import struct

import chests
import mapedit
import models

SMALLEST = 0.25                 # the least a box is across, in blocks
WIDEST = 100                    # anything wider is sky or fog, not an object
BRAZIER = "BP_Door_Brazier2"    # one of the pair at the camp's tower door: what devkit_fire is made of
NAMES = {"BP_LobbyAdventureHubMerchant_C": "RewardTotem", "BP_GoToTowerLevelActor_C": "TowerDoor",
         "BP_AM_Depth_C": "DepthPlane", "InstancedMeshesActor": "TowerPillarsAndWaterfall"}


def _level(pkg):
    """The number of the level export, where its list of actors starts, and the list."""
    number = next(n for n, e in enumerate(pkg.exports, 1) if pkg.ref_name(e["class"]) == "Level")
    pkg.props(pkg.exports[number - 1])
    at = pkg.at + 4                                           # past "has no guid"
    count = struct.unpack_from("<i", pkg.data, at)[0]
    return number, at, struct.unpack_from(f"<{count}i", pkg.data, at + 4)


def _root(pkg, actor):
    """The export number of an actor's root and where it is, or (None, None)."""
    root = pkg.props(pkg.exports[actor - 1]).get("RootComponent")
    if not root or root <= 0:
        return None, None
    return root, pkg.props(pkg.exports[root - 1]).get("RelativeLocation")


def things(library, group, tile_id, layers=()):
    """Everything seen in the map's own file and its layers, by key, in the form edits.movables gives."""
    found, seen, same = {}, {}, {}
    library.map_for(tile_id, group)                           # fills the list of maps
    unseen = sorted(stem[len(tile_id):] for stem in library.maps
                    if stem.startswith(tile_id.lower() + "_") and stem.endswith("_theme"))
    others = [layer for layer in unseen if layer.lower() not in {l.lower() for l in layers}]
    for layer in ("", *layers, *others):                      # older seasons last: not drawn, only kept in step
        for place, kind, name, low, high, pos in _in_map(library, group, tile_id + layer):
            ref = f"{layer}/{place}" if layer else str(place)
            twin = same.get((kind, pos))
            if twin and layer not in twin[1]:
                found[twin[0]].setdefault("also", []).append(ref)
                twin[1].add(layer)
                continue
            if layer in others:
                continue
            seen[name] = seen.get(name, 0) + 1
            key = f"object:{ref}"
            same[kind, pos] = (key, {layer})
            # the box hugs what is seen, not the blocks it touches; flat or unseen things keep something to click
            found[key] = {
                "label": name if seen[name] == 1 else f"{name} {seen[name]}", "kind": "object", "pos": list(pos),
                "offset": [round((low[i] + high[i]) / 2 - max(high[i] - low[i], SMALLEST) / 2 - pos[i], 3) for i in range(3)],
                "size": [round(max(high[i] - low[i], SMALLEST), 3) for i in range(3)], "blank": True}
    _seat(found)
    return found


def _box(thing):
    low = [thing["pos"][i] + thing["offset"][i] for i in range(3)]
    return low, [low[i] + thing["size"][i] for i in range(3)]


def _seat(found):
    """Note on each thing the much smaller ones standing on top of it, as the candle on the map table."""
    volume = lambda thing: thing["size"][0] * thing["size"][1] * thing["size"][2]
    for key, host in found.items():
        low, high = _box(host)
        if max(host["size"]) > 6 or host["size"][1] < 0.5:     # only furniture holds things: not pillars or floors
            continue
        riders = []
        for other, thing in found.items():
            bottom, top = _box(thing)
            middle = [(bottom[i] + top[i]) / 2 for i in (0, 2)]
            if other != key and volume(thing) * 4 < volume(host) and low[0] <= middle[0] <= high[0] \
                    and low[2] <= middle[1] <= high[2] and -0.35 <= bottom[1] - high[1] <= 0.35:
                riders.append(other)
        if riders:
            host["riders"] = riders


def _in_map(library, group, map_id):
    """(actor, its class, its name, lowest corner, highest corner, whole-block place) for what is seen in a map."""
    source = library.map_for(map_id, group)
    if not source or source.stem.lower() != map_id.lower():
        return
    parts = {}
    for part in library.scene(map_id, group):
        parts.setdefault(part.get("actor"), []).append(part)
    pkg = models.Package(source)
    listed = set(_level(pkg)[2])
    for actor, mine in parts.items():
        if actor not in listed or all(part.get("effect") == "light" for part in mine):   # a bare light: not shown
            continue
        place = _root(pkg, actor)[1]
        if place is None:
            continue
        at = (place[0] / 100, place[2] / 100, place[1] / 100)        # the game's height is its third number
        points = [v for part in mine for v in part.get("positions", [])]
        low = [min(points[i::3]) if points else at[i] for i in range(3)]
        high = [max(points[i::3]) if points else at[i] for i in range(3)]
        if any(high[i] - low[i] > WIDEST for i in range(3)):
            continue
        kind = pkg.ref_name(pkg.exports[actor - 1]["class"])
        kind = re.sub(r"_S\d+Lobby(_\d+)?(?=_C$)", "", kind)          # the season's own version of a thing
        name = mine[0]["name"] if kind in ("StaticMeshActor", "InstancedMeshesActor") else kind
        name = NAMES.get(kind, name)
        name = re.sub(r"^(BP|SM|SK)_|_C$", "", re.sub(r"^(BP|SM|SK)_", "", name))
        yield actor, kind, name, low, high, tuple(math.floor(v) for v in at)


def changes(things_here, moves, copies):
    """Of a tile's moves and copies, the ones that are objects: (moves, copies), and the rest of each."""
    ours = {key: to for key, to in moves.items() if key.startswith("object:")}
    added = [copy for copy in copies.values() if copy["of"].startswith("object:")]
    return (ours, added,
            {key: to for key, to in moves.items() if key not in ours},
            {key: copy for key, copy in copies.items() if not copy["of"].startswith("object:")})


def build(game, group, tile_id, things_here, moves, added, fires, kinds=None):
    """The tile's maps with these changes to their objects, as pak files.

    moves: {key: new position, or [] to take it out}. added: copies of objects. fires: places for new fires.
    """
    wanted = {}                                               # layer -> (moves by actor, copies by actor)
    def places(key):
        for ref in [key.split(":")[1], *things_here[key].get("also", [])]:
            layer, _, actor = ref.rpartition("/")
            yield wanted.setdefault(layer, ([], [])), int(actor)
    for copy in added:
        for (_, copies), actor in places(copy["of"]):
            copies.append((actor, copy["of"], copy["pos"]))
    for key, to in moves.items():
        for (shifts, _), actor in places(key):
            shifts.append((actor, key, to))
    if fires:
        wanted.setdefault("", ([], []))
    kinds = kinds or {}                                       # {layer: {actor: kind of chest}}
    for layer in kinds:
        wanted.setdefault(layer, ([], []))

    files = {}
    for layer, (shifts, copies) in wanted.items():
        with game.library_lock:
            source = game.library.map_for(tile_id + layer, group)
        data = chests.changed(game, chests.joined(source), kinds[layer]) if layer in kinds else None
        files.update(_build_map(game, source, things_here, shifts, copies, fires if not layer else [], data))
    return files


def _build_map(game, source, things_here, shifts, added, fires, data=None):
    data = data or source.read_bytes() + source.with_suffix(".uexp").read_bytes()
    pkg = models.Package.from_bytes(data)

    def moved_to(actor, key, to):
        """The game's own place for an actor moved from where the thing was to "to" (blocks)."""
        step = [to[i] - things_here[key]["pos"][i] for i in range(3)]
        x, y, z = _root(pkg, actor)[1]
        return (x + step[0] * 100, y + step[2] * 100, z + step[1] * 100)

    copies = {}
    for actor, key, pos in added:
        copies.setdefault(actor, []).append(moved_to(actor, key, pos))
    if fires:
        actor = next(n for n, e in enumerate(pkg.exports, 1) if e["name"] == BRAZIER)
        copies.setdefault(actor, []).extend(((x + 0.5) * 100, (z + 0.5) * 100, y * 100.0) for x, y, z in fires)
    roots, removed = {}, set()
    for actor, key, to in shifts:
        if to:
            roots[_root(pkg, actor)[0]] = moved_to(actor, key, to)
        else:
            removed.add(actor)

    for actor, spots in copies.items():                       # first: an original may be going away
        data = mapedit.copy_actor(data, actor, spots)
    for root, place in roots.items():
        data = mapedit._set(data, root - 1, "RelativeLocation", place)
    if removed:                                               # the level simply stops listing it
        pkg_now = models.Package.from_bytes(data)
        _, at, actors = _level(pkg_now)
        data = bytearray(data)
        for n, actor in enumerate(actors):
            if actor > 0 and models.carrier(pkg_now, actor) in removed:
                struct.pack_into("<i", data, at + 4 + n * 4, 0)
        data = bytes(data)

    head, body = mapedit.split(data)
    inside = "Dungeons/Content/" + source.relative_to(game.content).as_posix()
    return {inside: head, inside.rsplit(".", 1)[0] + ".uexp": body}
