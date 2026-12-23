"""Changing which kind of chest a map's own chest is.

The kinds are blueprints built on one another, with parts of the same names. A chest is changed by pointing its
actor and each part at the other kind, taken from a map of the game that has one; where it stands and everything
else about it stay. A hidden chest stays hidden. Not tried in game.

A diamond chest has one drop the others lack, of an artifact. Changed from diamond, that part is made into a plain
component that drops nothing. Changed into diamond, a chest does not gain it.
"""
import struct

import mapedit
import models

KINDS = (("Wooden", "wooden chest"), ("Fancy", "fancy chest"), ("Deluxe", "diamond / obsidian chest"))


def parse(class_name):
    """("Fancy", True) for BP_FancyChest_Hidden_C, or None if it is not one that can be changed."""
    for kind, _ in KINDS:
        for hidden in (False, True):
            if class_name == f"BP_{kind}Chest{'_Hidden' if hidden else ''}_C":
                return kind, hidden
    return None


def class_of(kind, hidden):
    return f"BP_{kind}Chest{'_Hidden' if hidden else ''}_C"


def joined(path):
    return path.read_bytes() + path.with_suffix(".uexp").read_bytes()


def donor(game, class_name):
    """(bytes, actor number) of a chest of this class somewhere in the game."""
    found = game.__dict__.setdefault("chest_donors", {})
    if class_name not in found:
        for file in sorted(game.content.rglob("*.umap")):
            if game.imported(file) or class_name.encode() not in file.read_bytes():
                continue
            data = joined(file)
            pkg = models.Package.from_bytes(data)
            number = next((n for n, e in enumerate(pkg.exports, 1) if pkg.ref_name(e["class"]) == class_name), None)
            if number:
                found[class_name] = data, number
                break
        else:
            raise ValueError(f"no map of the game has a {class_name}")
    return found[class_name]


def _field(data, key):
    return struct.unpack_from("<i", data, mapedit._header_fields(models.Package.from_bytes(data))[key])[0]


def _import(data, source, index):
    """The package with the source's import "index" (and what holds it) listed too, and its number here."""
    if index >= 0:
        return data, index
    at = _field(source, "imports") + (-index - 1) * 28
    words = [models.Package.from_bytes(source).names[struct.unpack_from("<i", source, at + o)[0]] for o in (0, 8, 20)]
    numbers = [struct.unpack_from("<i", source, at + o)[0] for o in (4, 12, 24)]
    data, outer = _import(data, source, struct.unpack_from("<i", source, at + 16)[0])
    return _listed(data, words, numbers, outer)


def _listed(data, words, numbers, outer):
    """The package with this import listed, once, and its number."""
    ids = []
    for word in words:
        data, n = mapedit._add_name(data, word)
        ids.append(n)
    entry = struct.pack("<iiiiiii", ids[0], numbers[0], ids[1], numbers[1], outer, ids[2], numbers[2])
    start, count = _field(data, "imports"), _field(data, "imports_n")
    for n in range(count):
        if data[start + n * 28: start + n * 28 + 28] == entry:
            return data, -(n + 1)
    end = start + count * 28
    out = bytearray(mapedit._splice(data, end, end, entry))
    struct.pack_into("<i", out, mapedit._header_fields(models.Package.from_bytes(data))["imports_n"], count + 1)
    return bytes(out), -(count + 1)


def _load_order(data, number):
    """An export's four runs of what must be there before it."""
    table, preload = _field(data, "exports"), _field(data, "preload")
    first, *sizes = struct.unpack_from("<5i", data, table + (number - 1) * 104 + 84)
    runs = []
    for size in sizes:
        runs.append(list(struct.unpack_from(f"<{size}i", data, preload + first * 4)) if first >= 0 else [])
        first += size
    return runs


def _set_load_order(data, number, runs):
    start, count = _field(data, "preload"), _field(data, "preload_n")
    flat = [x for run in runs for x in run]
    end = start + count * 4
    out = bytearray(mapedit._splice(data, end, end, struct.pack(f"<{len(flat)}i", *flat)))
    struct.pack_into("<i", out, mapedit._header_fields(models.Package.from_bytes(data))["preload_n"],
                     count + len(flat))
    record = _field(bytes(out), "exports") + (number - 1) * 104
    struct.pack_into("<5i", out, record + 84, count, *(len(run) for run in runs))
    return bytes(out)


def _switch_off(data, number):
    """Make export "number", a drop the new kind of chest lacks, a component that does nothing."""
    data, engine = _listed(data, ["/Script/CoreUObject", "Package", "/Script/Engine"], [0, 0, 0], 0)
    data, cls = _listed(data, ["/Script/CoreUObject", "Class", "ActorComponent"], [0, 0, 0], engine)
    data, template = _listed(data, ["/Script/Engine", "ActorComponent", "Default__ActorComponent"], [0, 0, 0], engine)
    out = bytearray(data)
    record = _field(data, "exports") + (number - 1) * 104
    struct.pack_into("<i", out, record, cls)
    struct.pack_into("<i", out, record + 8, template)
    data = bytes(out)
    before_serial, serial, _, create = _load_order(data, number)
    own = lambda run: [x for x in run if x > 0]
    return _set_load_order(data, number, [own(before_serial), own(serial), [cls, template], own(create)])


def retarget(game, data, actor, kind):
    """The map with the chest in export "actor" made into this kind."""
    pkg = models.Package.from_bytes(data)
    now = parse(pkg.ref_name(pkg.exports[actor - 1]["class"]))
    if not now:
        raise ValueError("that is not a chest that can be changed")
    if now[0] == kind:
        return data
    source, other = donor(game, class_of(kind, now[1]))
    theirs = models.Package.from_bytes(source)
    parts = {e["name"]: n for n, e in enumerate(theirs.exports, 1) if e["outer"] == other}
    pairs = [(actor, other)] + [(n, parts[e["name"]]) for n, e in enumerate(pkg.exports, 1)
                                if e["outer"] == actor and e["name"] in parts]
    extra = [n for n, e in enumerate(pkg.exports, 1) if e["outer"] == actor and e["name"] not in parts
             and pkg.ref_name(e["class"]) == "PredefinedItemDropComponent"]
    for number in extra:
        data = _switch_off(data, number)
    for mine, their in pairs:
        e = theirs.exports[their - 1]
        data, cls = _import(data, source, e["class"])
        data, template = _import(data, source, e["template"])
        out = bytearray(data)
        record = _field(data, "exports") + (mine - 1) * 104
        struct.pack_into("<i", out, record, cls)
        struct.pack_into("<i", out, record + 8, template)
        data = bytes(out)
        # what must load first: their assets and blueprints, and this map's own objects as before
        runs = []
        for old, new in zip(_load_order(data, mine), _load_order(source, their)):
            wanted = []
            for index in (x for x in new if x < 0):
                data, here = _import(data, source, index)
                wanted.append(here)
            runs.append(wanted + [x for x in old if x > 0])
        data = _set_load_order(data, mine, runs)
        # assets named in the part's own settings (its sound, its opening animation)
        now_pkg = models.Package.from_bytes(data)
        x, spots, want = now_pkg.exports[mine - 1], [], []
        mapedit._references(now_pkg, x["at"], x["at"] + x["size"], spots)
        mapedit._references(theirs, e["at"], e["at"] + e["size"], want)
        if len(spots) == len(want):
            for spot, their_spot in zip(spots, want):
                index = struct.unpack_from("<i", theirs.data, their_spot)[0]
                if index < 0 and struct.unpack_from("<i", data, spot)[0] < 0:
                    data, here = _import(data, source, index)
                    at = models.Package.from_bytes(data).exports[mine - 1]["at"] + spot - x["at"]
                    out = bytearray(data)
                    struct.pack_into("<i", out, at, here)
                    data, x = bytes(out), models.Package.from_bytes(bytes(out)).exports[mine - 1]
                    spots = []
                    fresh = models.Package.from_bytes(data)
                    mapedit._references(fresh, x["at"], x["at"] + x["size"], spots)
    return data


def places(things, saved):
    """Saved chest kinds as {layer: {actor number: kind}}, leaving out any whose chest is no longer there."""
    out = {}
    for key, entry in saved.items():
        if key in things and things[key]["pos"] == entry["pos"]:
            for ref in [key.split(":")[1], *things[key].get("also", [])]:
                layer, _, actor = ref.rpartition("/")
                out.setdefault(layer, {})[int(actor)] = entry["kind"]
    return out


def changed(game, data, changes):
    """The map with each of these actors that is a chest made into its kind."""
    for actor, kind in changes.items():
        pkg = models.Package.from_bytes(data)
        if parse(pkg.ref_name(pkg.exports[actor - 1]["class"])):
            data = retarget(game, data, actor, kind)
    return data


def view(game, group, tile_id, actor, chosen):
    """What the panel shows for a map's own object, if it is a chest that can be changed."""
    file = game.library.map_for(tile_id, group)
    pkg = models.Package(file)
    now = 0 < actor <= len(pkg.exports) and parse(pkg.ref_name(pkg.exports[actor - 1]["class"]))
    if not now:
        return {"chest": None}
    return {"chest": {"game": now[0], "chosen": chosen, "hidden": now[1],
                      "choices": [list(k) for k in KINDS]}}
