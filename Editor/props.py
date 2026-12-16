"""What stands about inside a shop (barrels, chests, furnaces, signs), each as a thing of its own.

A shop's maps are the level's prop pieces, one for each upgrade stage. Loose scenery there is one actor placing many
meshes, so a prop is either one such placement, "<export>.<number>", or a whole actor, "<export>". A thing's key is
"prop:<piece>/<that>", and "also" lists the same thing in the shop's other stages, which are changed with it.
Its position is where it stands while the shop is at home: a moved shop takes its props along.
Copies are one more placement in the same list, or a copy of the actor.
"""
import math
import re
import struct

import mapedit
import models
import objects

SMALLEST = objects.SMALLEST


def things(library, group, areas):
    """Every prop of the tile's marked areas, by key, in the form edits.movables gives."""
    found, same, seen = {}, {}, {}
    for area in areas:
        shop, home = f"region:{area['region']}", area["pos"]
        for piece, _ in area["variants"]:
            origin = (home[0], home[1] - piece.get("y", 0), home[2])
            for ref, name, low, high in _in_piece(library, group, piece["id"]):
                low = [origin[i] + low[i] for i in range(3)]
                high = [origin[i] + high[i] for i in range(3)]
                spot = (shop, name, *(round((low[i] + high[i]) / 2, 1) for i in range(3)))
                full = f"{piece['id']}/{ref}"
                twin = same.get(spot)
                if twin and piece["id"] not in found[twin]["pieces"]:
                    found[twin]["pieces"].append(piece["id"])
                    found[twin].setdefault("also", []).append(full)
                    continue
                key = f"prop:{full}"
                if key in found:
                    continue
                same[spot] = key
                seen[shop, name] = seen.get((shop, name), 0) + 1
                pos = [math.floor((low[0] + high[0]) / 2), math.floor(low[1] + 0.001), math.floor((low[2] + high[2]) / 2)]
                found[key] = {
                    "label": name if seen[shop, name] == 1 else f"{name} {seen[shop, name]}", "kind": "prop", "pos": pos,
                    "offset": [round((low[i] + high[i]) / 2 - max(high[i] - low[i], SMALLEST) / 2 - pos[i], 3)
                               for i in range(3)],
                    "size": [round(max(high[i] - low[i], SMALLEST), 3) for i in range(3)],
                    "blank": True, "shop": shop, "pieces": [piece["id"]]}
    return found


def _in_piece(library, group, piece_id):
    """(reference, name, lowest corner, highest corner) for what is seen in a piece's map, in its own blocks."""
    source = library.map_for(piece_id, group)
    if not source or source.stem.lower() != piece_id.lower():
        return
    parts = {}
    for part in library.scene(piece_id, group):
        ref = part.get("copy") or str(part.get("actor"))
        parts.setdefault(ref, []).append(part)
    if not parts:
        return
    pkg = models.Package(source)
    listed = set(objects._level(pkg)[2])
    for ref, mine in parts.items():
        points = [v for part in mine for v in part.get("positions", [])]
        if not points:                                        # only light or smoke: nothing to take hold of
            continue
        low = [min(points[i::3]) for i in range(3)]
        high = [max(points[i::3]) for i in range(3)]
        if "." in ref:
            name = mine[0]["name"]
        else:
            actor = int(ref)
            if actor not in listed or objects._root(pkg, actor)[1] is None:
                continue
            kind = pkg.ref_name(pkg.exports[actor - 1]["class"])
            name = mine[0]["name"] if kind in ("StaticMeshActor", "InstancedMeshesActor") else kind
        name = re.sub(r"_C$", "", re.sub(r"^(BP|SM|SK)_", "", name))
        yield ref, re.sub(r"^(BP|SM|SK)_", "", name), low, high


def build(game, group, things_here, moves, added=()):
    """The shops' maps with these props changed, as pak files.

    moves: {key: new place, or [] to take it out}. added: copies, each {"of": key, "pos": place}.
    """
    wanted = {}                                               # piece -> ([moves], [copies]) by reference
    def places(key):
        for full in [key.split(":", 1)[1], *things_here[key].get("also", [])]:
            piece, ref = full.rsplit("/", 1)
            yield wanted.setdefault(piece, ([], [])), ref
    for key, to in moves.items():
        for (changes, _), ref in places(key):
            changes.append((ref, key, to))
    for copy in added:
        for (_, copies), ref in places(copy["of"]):
            copies.append((ref, copy["of"], copy["pos"]))
    files = {}
    for piece, (changes, copies) in wanted.items():
        with game.library_lock:
            source = game.library.map_for(piece, group)
            data = source.read_bytes() + source.with_suffix(".uexp").read_bytes()
            components, shifts, actors = {}, [], []
            for ref, key, to in changes:
                if "." in ref:
                    component, number = map(int, ref.split("."))
                    step = [to[i] - things_here[key]["pos"][i] for i in range(3)] if to else None
                    components.setdefault(component, ([], []))[0].append((number, step))
                else:
                    shifts.append((int(ref), key, to))
            for ref, key, pos in copies:
                if "." in ref:
                    component, number = map(int, ref.split("."))
                    step = [pos[i] - things_here[key]["pos"][i] for i in range(3)]
                    components.setdefault(component, ([], []))[1].append((number, step))
                else:
                    actors.append((int(ref), key, pos))
            for component, (changed, extra) in components.items():
                data = _place(game.library, data, component - 1, changed, extra)
        files.update(objects._build_map(game, source, things_here, shifts, actors, [], data=data))
    return files


def _tags(pkg, export):
    """Where each setting of an export is: name -> (where its size is written, where its value starts)."""
    d, at, found = pkg.data, export["at"], {}
    while True:
        name = pkg.name_at(at)
        if name in ("None", "?"):
            return found, at + 8
        kind, size = pkg.name_at(at + 8), struct.unpack_from("<i", d, at + 16)[0]
        value = at + 24 + {"StructProperty": 24, "ByteProperty": 8, "EnumProperty": 8, "ArrayProperty": 8,
                           "SetProperty": 8, "MapProperty": 16, "BoolProperty": 1}.get(kind, 0)
        value += 1 + (16 if d[value] else 0)
        found[name] = (at + 16, value)
        at = value + size


class Placements:
    """An instanced component's lists, taken apart. The game keeps them twice over: the matrices, and a copy
    ready for drawing (where each one is, its shadow picture and its turning), in an order of its own."""

    def __init__(self, pkg, export):
        d, end = pkg.data, export["at"] + export["size"]
        at, self.matrices = models.instance_array(pkg, export)
        n = len(self.matrices)
        self.tags, tail = _tags(pkg, export)
        word = lambda where: struct.unpack_from("<i", d, where)[0]
        self.props = bytearray(d[export["at"]:tail])
        self.before = bytes(d[tail:at])
        self.matrix = [bytearray(d[at + 8 + i * 64:at + 72 + i * 64]) for i in range(n)]
        at += 8 + n * 64
        size, flag, count = word(at), word(at + 8), word(at + 12)
        if size != 32 + 48 * n or count != n:
            raise ValueError(f"{export['name']}: its drawing lists are not as expected")
        self.flag = flag
        at += 16
        self.drawn = []                                       # origins, shadow pictures, turnings
        for each in (16, 8, 24):
            if (word(at), word(at + 4)) != (each, n):
                raise ValueError(f"{export['name']}: its drawing lists are not as expected")
            self.drawn.append([bytearray(d[at + 8 + i * each:at + 8 + (i + 1) * each]) for i in range(n)])
            at += 8 + n * each
        boxes = word(at + 4)
        if word(at) != 64 or at + 8 + boxes * 64 != end:
            raise ValueError(f"{export['name']}: its boxes are not as expected")
        self.boxes = [bytearray(d[at + 8 + i * 64:at + 72 + i * 64]) for i in range(boxes)]
        self.start = export["at"]
        order = self._numbers("InstanceReorderTable", export)
        self.order = order if len(order) == n else list(range(n))   # copy number -> place in the drawing lists

    def _numbers(self, name, export):
        if name not in self.tags:
            return []
        value = self.tags[name][1] - self.start
        count = struct.unpack_from("<i", self.props, value)[0]
        return list(struct.unpack_from(f"<{count}i", self.props, value + 4))

    def move(self, number, own):
        """Move copy "number" by "own", in the component's own measure."""
        for block, at in ((self.matrix[number], 48), (self.drawn[0][self.order[number]], 0)):
            old = struct.unpack_from("<3f", block, at)
            struct.pack_into("<3f", block, at, *(old[i] + own[i] for i in range(3)))

    def hide(self, number):
        """No size: not drawn, and nothing to bump into."""
        self.matrix[number][:48] = bytes(48)
        self.drawn[2][self.order[number]][:] = bytes(24)

    def add(self, matrix, origin, shadow, turning, own):
        """One more, like the one these came from, "own" away from it."""
        number = len(self.matrix)
        self.matrix.append(bytearray(matrix))
        for blocks, block in zip(self.drawn, (origin, shadow, turning)):
            blocks.append(bytearray(block))
        self.order.append(number)
        self.move(number, own)
        for box in self.boxes:                                # the boxes that ended with the last one now end here
            if struct.unpack_from("<i", box, 36)[0] == number - 1:
                struct.pack_into("<i", box, 36, number)

    def take(self, number):
        """What "add" needs to make more of copy "number", as it is now."""
        place = self.order[number]
        return bytes(self.matrix[number]), *(bytes(blocks[place]) for blocks in self.drawn)

    def widen(self, low, high):
        """The game only draws copies inside the boxes it worked out for them: make those big enough."""
        root = bytes(self.boxes[0][0:12] + self.boxes[0][16:28])
        for box in self.boxes:
            for offset, more in ((0, low), (16, high)):
                old = struct.unpack_from("<3f", box, offset)
                struct.pack_into("<3f", box, offset, *(old[i] + more[i] for i in range(3)))
        whole = self.props.find(root)                         # the component's own copy of the outermost box
        if whole >= 0:
            self.props[whole:whole + 24] = self.boxes[0][0:12] + self.boxes[0][16:28]

    def bytes(self, had):
        """The export again. had: how many there were before."""
        n, more = len(self.matrix), len(self.matrix) - had
        props = bytearray(self.props)
        for name in ("NumBuiltInstances", "InstanceCountToRender"):
            if more and name in self.tags:
                value = self.tags[name][1] - self.start
                struct.pack_into("<i", props, value, struct.unpack_from("<i", props, value)[0] + more)
        # lists of which copy is where; from the last, so that the places found earlier still hold
        for name in sorted((n_ for n_ in ("SortedInstances", "InstanceReorderTable") if more and n_ in self.tags),
                           key=lambda n_: -self.tags[n_][1]):
            size_at, value = (where - self.start for where in self.tags[name])
            count = struct.unpack_from("<i", props, value)[0]
            if count != had:
                continue
            struct.pack_into("<i", props, value, n)
            struct.pack_into("<i", props, size_at, 4 + 4 * n)
            props[value + 4 + 4 * had:value + 4 + 4 * had] = struct.pack(f"<{more}i", *range(had, n))
        out = bytes(props) + self.before + struct.pack("<ii", 64, n) + b"".join(self.matrix)
        out += struct.pack("<qii", 32 + 48 * n, self.flag, n)
        for each, blocks in zip((16, 8, 24), self.drawn):
            out += struct.pack("<ii", each, n) + b"".join(blocks)
        return out + struct.pack("<ii", 64, len(self.boxes)) + b"".join(self.boxes)


def _place(library, data, number, changes, extra):
    """The map with some of one instanced component's copies moved, hidden or added."""
    pkg = models.Package.from_bytes(data)
    export = pkg.exports[number]
    chain = library.transforms(library.merged(pkg, export))
    origin = models.in_blocks(chain, (0, 0, 0))
    axes = [models.in_blocks(chain, tuple(float(i == k) for i in range(3))) for k in range(3)]
    own = lambda step: _solve([[axes[k][r] - origin[r] for k in range(3)] for r in range(3)], step)
    lists = Placements(pkg, export)
    had = len(lists.matrix)
    low, high, taken = [0.0] * 3, [0.0] * 3, [(lists.take(n), own(step)) for n, step in extra]
    steps = []
    for n, step in changes:
        if step is None:
            lists.hide(n)
        else:
            steps.append(own(step))
            lists.move(n, steps[-1])
    for source, step in taken:                                # taken first: the original may have gone since
        lists.add(*source, step)
        steps.append(step)
    for step in steps:
        low = [min(low[i], step[i]) for i in range(3)]
        high = [max(high[i], step[i]) for i in range(3)]
    if steps:
        lists.widen(low, high)
    return mapedit.resized(data, number, lists.bytes(had))


def _solve(m, v):
    """x for m x = v, three by three."""
    det = lambda a: (a[0][0] * (a[1][1] * a[2][2] - a[1][2] * a[2][1]) - a[0][1] * (a[1][0] * a[2][2] - a[1][2] * a[2][0])
                     + a[0][2] * (a[1][0] * a[2][1] - a[1][1] * a[2][0]))
    whole = det(m)
    return [det([[v[r] if c == k else m[r][c] for c in range(3)] for r in range(3)]) / whole for k in range(3)]
