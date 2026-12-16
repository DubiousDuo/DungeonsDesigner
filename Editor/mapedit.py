"""Change a property in a cooked Unreal Engine 4.22 map, for the pieces the devkit makes from the game's maps."""
import struct
import zlib

import models


def _header_fields(pkg):
    """Where the package summary keeps each count and offset that moves when bytes are added."""
    d, at = pkg.data, 20

    def number(size=4):
        nonlocal at
        at += size
        return at - size

    def skip_string():
        nonlocal at
        length = struct.unpack_from("<i", d, at)[0]
        at += 4 + (-length * 2 if length < 0 else length)

    versions = struct.unpack_from("<i", d, number())[0]
    at += versions * 20
    fields = {"header": number()}
    skip_string()
    number()                                                  # package flags
    fields["names_n"], fields["names"] = number(), number()
    fields["text_n"], fields["text"] = number(), number()
    for key in ("exports_n", "exports", "imports_n", "imports", "depends", "soft_n", "soft", "search", "thumbs"):
        fields[key] = number()
    at += 16                                                  # guid
    generations = struct.unpack_from("<i", d, number())[0]
    at += generations * 8
    for _ in range(2):                                        # the engine versions that saved it
        at += 10
        skip_string()
    number()                                                  # compression
    chunks = struct.unpack_from("<i", d, number())[0]
    assert chunks == 0
    number()                                                  # source
    for _ in range(struct.unpack_from("<i", d, number())[0]):
        skip_string()
    fields["assets"] = number()
    fields["bulk"] = number(8)
    fields["world"] = number()
    chunk_ids = struct.unpack_from("<i", d, number())[0]
    at += chunk_ids * 4
    fields["preload_n"], fields["preload"] = number(), number()
    return fields


T = []                                                        # the engine's table for its older checksum
for i in range(256):
    c = i << 24
    for _ in range(8):
        c = ((c << 1) ^ 0x04C11DB7 if c & 0x80000000 else c << 1) & 0xFFFFFFFF
    T.append(c)


def _entry(name):
    """A name as the package lists it. The game finds names by the two checksums, so they have to be right."""
    old = 0
    for byte in name.upper().encode("ascii"):
        old = (old >> 8) ^ T[(old ^ byte) & 0xFF]
    return (struct.pack("<i", len(name) + 1) + name.encode("ascii") + b"\0"
            + struct.pack("<HH", old & 0xFFFF, zlib.crc32(name.encode("utf-32-le")) & 0xFFFF))


def _name_spans(data, fields):
    """Where each name starts and ends."""
    at = struct.unpack_from("<i", data, fields["names"])[0]
    for _ in range(struct.unpack_from("<i", data, fields["names_n"])[0]):
        length = struct.unpack_from("<i", data, at)[0]
        end = at + 4 + (-length * 2 if length < 0 else length) + 4
        yield at, end
        at = end


def _splice(data, start, end, new):
    """The package with the header bytes from "start" to "end" replaced, and every place that moves corrected."""
    pkg = models.Package.from_bytes(data)
    fields = _header_fields(pkg)
    more = len(new) - (end - start)
    out = bytearray(data)
    for key in ("header", "names", "text", "exports", "imports", "depends", "soft", "search", "thumbs",
                "assets", "world", "preload"):
        offset = struct.unpack_from("<i", out, fields[key])[0]
        if key == "header" or offset >= end and key != "names":
            struct.pack_into("<i", out, fields[key], offset + more)
    struct.pack_into("<q", out, fields["bulk"], struct.unpack_from("<q", out, fields["bulk"])[0] + more)
    table = struct.unpack_from("<i", data, fields["exports"])[0]
    for n in range(struct.unpack_from("<i", data, fields["exports_n"])[0]):
        at = table + n * 104 + 36
        struct.pack_into("<q", out, at, struct.unpack_from("<q", out, at)[0] + more)
    out[start:end] = new
    return bytes(out)


def resized(data, number, body):
    """The package with export "number" holding these bytes instead, of whatever length."""
    pkg = models.Package.from_bytes(data)
    export, fields = pkg.exports[number], _header_fields(pkg)
    more = len(body) - export["size"]
    out = bytearray(data)
    table = struct.unpack_from("<i", data, fields["exports"])[0]
    for n, other in enumerate(pkg.exports):
        if n == number:
            struct.pack_into("<q", out, table + n * 104 + 28, len(body))
        elif other["at"] > export["at"]:
            struct.pack_into("<q", out, table + n * 104 + 36, other["at"] + more)
    struct.pack_into("<q", out, fields["bulk"], struct.unpack_from("<q", out, fields["bulk"])[0] + more)
    out[export["at"]:export["at"] + export["size"]] = body
    return bytes(out)


def _add_name(data, name):
    """The package with one more name at the end of its list, and that name's number."""
    pkg = models.Package.from_bytes(data)
    if name in pkg.names:
        return data, pkg.names.index(name)
    fields = _header_fields(pkg)
    end = list(_name_spans(data, fields))[-1][1]
    out = bytearray(_splice(data, end, end, _entry(name)))
    struct.pack_into("<i", out, fields["names_n"], len(pkg.names) + 1)    # the counts sit before the change
    return bytes(out), len(pkg.names)


def _rename(data, old, new):
    """Every name with "old" in it says "new" instead: the map's world, its script class and its own path."""
    number = 0
    while True:
        pkg = models.Package.from_bytes(data)
        if number >= len(pkg.names):
            return data
        start, end = list(_name_spans(data, _header_fields(pkg)))[number]
        length = struct.unpack_from("<i", data, start)[0]
        name = data[start + 4:start + 3 + length].decode("ascii")
        if old in name:
            data = _splice(data, start, end, _entry(name.replace(old, new)))
        number += 1


def _set(data, number, name, value):
    """Give export "number" this property: three floats are a Vector, a whole number is an object reference."""
    vector = isinstance(value, (tuple, list))
    words = [name, "StructProperty", "Vector"] if vector else [name, "ObjectProperty"]
    ids = []
    for word in words:
        data, at = _add_name(data, word)
        ids.append(struct.pack("<ii", at, 0))
    body = struct.pack("<3f", *value) if vector else struct.pack("<i", value)

    pkg = models.Package.from_bytes(data)
    export = pkg.exports[number]
    there = name in pkg.props(export)
    end = pkg.at - 8                                          # where the list of properties ends
    if there:
        pkg.at = export["at"]
        while pkg.name_at(pkg.at) != name:
            size = struct.unpack_from("<i", data, pkg.at + 16)[0]
            kind = pkg.name_at(pkg.at + 8)
            pkg.at += 24 + {"StructProperty": 24, "ByteProperty": 8, "EnumProperty": 8, "ArrayProperty": 8,
                            "SetProperty": 8, "MapProperty": 16, "BoolProperty": 1}.get(kind, 0)
            pkg.at += 1 + (16 if data[pkg.at] else 0) + size
        start = pkg.at + (49 if vector else 25)
        return data[:start] + body + data[start + len(body):]

    tag = ids[0] + ids[1] + struct.pack("<ii", len(body), 0)
    if vector:
        tag += ids[2] + bytes(16)
    tag += b"\0" + body
    fields = _header_fields(pkg)
    out = bytearray(data)
    table = struct.unpack_from("<i", data, fields["exports"])[0]
    for n, other in enumerate(pkg.exports):
        if n == number:
            struct.pack_into("<q", out, table + n * 104 + 28, export["size"] + len(tag))
        elif other["at"] > export["at"]:
            struct.pack_into("<q", out, table + n * 104 + 36, other["at"] + len(tag))
    struct.pack_into("<q", out, fields["bulk"], struct.unpack_from("<q", out, fields["bulk"])[0] + len(tag))
    out[end:end] = tag
    return bytes(out)


def changed(source, changes, new_name):
    """The map "source" with these changes, under its new name, as (the .umap bytes, the .uexp bytes).

    changes: (export name, the name of what owns it, property, value)
    """
    data = source.read_bytes() + source.with_suffix(".uexp").read_bytes()
    for name, owner, prop, value in changes:
        pkg = models.Package.from_bytes(data)
        number = next(n for n, e in enumerate(pkg.exports)
                      if e["name"] == name and pkg.ref_name(e["outer"]) == owner)
        data = _set(data, number, prop, value)
    return split(_rename(data, source.stem, new_name))


def split(data):
    """A joined package as (the .umap bytes, the .uexp bytes)."""
    pkg = models.Package.from_bytes(data)
    header = struct.unpack_from("<i", data, _header_fields(pkg)["header"])[0]
    return data[:header], data[header:]


# Structs stored as plain numbers rather than as their own list of properties.
PLAIN = {"Vector", "Vector2D", "Vector4", "Rotator", "Quat", "Color", "LinearColor", "Guid", "IntPoint",
         "IntVector", "Box", "Box2D", "Transform_NetQuantize", "DateTime", "Timespan"}


def _references(pkg, at, end, out):
    """Where in a list of properties an object is pointed at: the places of those numbers."""
    d = pkg.data
    number = lambda where: struct.unpack_from("<i", d, where)[0]
    while at + 8 <= end:
        name = pkg.name_at(at)
        if name in ("None", "?"):
            return at + 8
        kind, size = pkg.name_at(at + 8), number(at + 16)
        at += 24
        inner = None
        if kind == "StructProperty":
            inner = pkg.name_at(at)
            at += 24
        elif kind == "BoolProperty":
            at += 1
        elif kind in ("ByteProperty", "EnumProperty", "ArrayProperty", "SetProperty"):
            inner = pkg.name_at(at)
            at += 8
        elif kind == "MapProperty":
            raise ValueError(f"{name}: a map property, which this does not handle")
        at += 1 + (16 if d[at] else 0)
        if kind in ("ObjectProperty", "WeakObjectProperty", "InterfaceProperty", "DelegateProperty"):
            out.append(at)
        elif kind == "MulticastDelegateProperty":
            out.extend(at + 4 + n * 12 for n in range(number(at)))
        elif kind == "StructProperty" and inner not in PLAIN:
            _references(pkg, at, at + size, out)
        elif kind in ("ArrayProperty", "SetProperty"):
            if inner == "ObjectProperty":
                out.extend(at + 4 + n * 4 for n in range(number(at)))
            elif inner == "StructProperty":
                item = at + 4 + 24 + 25                     # the count, then one tag shared by every item
                if pkg.name_at(at + 4 + 24) not in PLAIN:
                    for _ in range(number(at)):
                        item = _references(pkg, item, at + size, out)
        at += size
    return at


def copy_actor(data, actor, places):
    """The map with one more of the actor in export "actor" (and everything it owns) at each of "places".

    A place is where the actor's root goes, in the game's units. The copies are new exports with their own
    entries in the load order, and the level lists them beside the original.
    """
    pkg = models.Package.from_bytes(data)
    fields = _header_fields(pkg)
    value = lambda key: struct.unpack_from("<i", data, fields[key])[0]
    count, table, preload = value("exports_n"), value("exports"), value("preload")
    deps = list(struct.unpack_from(f"<{value('preload_n')}i", data, preload))
    level = next(n for n, e in enumerate(pkg.exports, 1) if pkg.ref_name(e["class"]) == "Level")
    riders = [n for n, e in enumerate(pkg.exports, 1)          # actors hung from this one come along
              if n != actor and e["outer"] == level and models.carrier(pkg, n) == actor]
    group = [actor, *riders]
    for owner in group:                                        # everything they own, however deep
        group += [n for n, e in enumerate(pkg.exports, 1) if e["outer"] == owner]
    root = pkg.props(pkg.exports[actor - 1])["RootComponent"]

    records, bodies, new_actors = [], [], []
    for copy, place in enumerate(places):
        renumber = {old: count + len(records) + i + 1 for i, old in enumerate(group)}
        for old in group:
            export = pkg.exports[old - 1]
            record = bytearray(data[table + (old - 1) * 104: table + old * 104])
            outer = struct.unpack_from("<i", record, 12)[0]
            struct.pack_into("<i", record, 12, renumber.get(outer, outer))
            if old == actor or old in riders:
                struct.pack_into("<i", record, 20, 1000 + renumber[old])   # a name no other copy has
                new_actors.append(renumber[old])
            first, *sizes = struct.unpack_from("<5i", record, 84)
            if first >= 0:
                mine = deps[first:first + sum(sizes)]
                struct.pack_into("<i", record, 84, len(deps))
                deps += [renumber.get(x, x) for x in mine]
            body = bytearray(data[export["at"]:export["at"] + export["size"]])
            where = []
            _references(pkg, export["at"], export["at"] + export["size"], where)
            for at in where:
                target = struct.unpack_from("<i", data, at)[0]
                if target in renumber:
                    struct.pack_into("<i", body, at - export["at"], renumber[target])
            if old == root:
                pkg.props(export)
                at = export["at"]
                while pkg.name_at(at) != "RelativeLocation":
                    size = struct.unpack_from("<i", data, at + 16)[0]
                    kind = pkg.name_at(at + 8)
                    at += 24 + {"StructProperty": 24, "ByteProperty": 8, "EnumProperty": 8, "ArrayProperty": 8,
                                "SetProperty": 8, "BoolProperty": 1}.get(kind, 0)
                    at += 1 + size
                struct.pack_into("<3f", body, at + 49 - export["at"], *place)
            records.append(record)
            bodies.append(bytes(body))

    # the level lists its actors after its properties, and must have each one made before it reads that list
    export = pkg.exports[level - 1]
    pkg.props(export)
    listed = pkg.at + 4                                       # past "has no guid"
    actors = struct.unpack_from("<i", data, listed)[0]
    end_of_list = listed + 4 + actors * 4
    assert actor in struct.unpack_from(f"<{actors}i", data, listed + 4), "the level does not list that actor"
    level_record = table + (level - 1) * 104
    first, before_ss, before_cs, before_sc, before_cc = struct.unpack_from("<5i", data, level_record + 84)
    cut = first + before_ss + before_cs                       # the end of "create before serialising"
    deps[cut:cut] = new_actors
    added = len(new_actors)

    out = bytearray(data)
    struct.pack_into("<i", out, level_record + 84 + 8, before_cs + added)
    for n in range(count):                                    # later runs of the load order moved along
        at = level_record if n == level - 1 else table + n * 104
        start = struct.unpack_from("<i", out, at + 84)[0]
        if n != level - 1 and start >= cut:
            struct.pack_into("<i", out, at + 84, start + added)
    for record in records:
        start = struct.unpack_from("<i", record, 84)[0]
        if start >= cut:
            struct.pack_into("<i", record, 84, start + added)

    # the level's actor list grows: it is in the .uexp, so only what follows it in the file moves
    grow = struct.pack(f"<{added}i", *new_actors)
    struct.pack_into("<i", out, listed, actors + added)
    struct.pack_into("<q", out, level_record + 28, export["size"] + len(grow))
    for n, other in enumerate(pkg.exports):
        if other["at"] > export["at"]:
            struct.pack_into("<q", out, table + n * 104 + 36, other["at"] + len(grow))
    struct.pack_into("<q", out, fields["bulk"], struct.unpack_from("<q", out, fields["bulk"])[0] + len(grow))
    out[end_of_list:end_of_list] = grow

    # the new exports' data goes at the end, before the closing mark; offsets are filled in once all has moved
    tail = len(out) - 4
    offsets, at = [], tail
    for body in bodies:
        offsets.append(at)
        at += len(body)
    out[tail:tail] = b"".join(bodies)
    struct.pack_into("<q", out, fields["bulk"], struct.unpack_from("<q", out, fields["bulk"])[0] + at - tail)
    for record, offset, body in zip(records, offsets, bodies):
        struct.pack_into("<qq", record, 28, len(body), offset)
    data = bytes(out)

    # The header. First the new table entries, so that the two changes after it move their data along too.
    block = bytearray(b"".join(bytes(r) for r in records))
    for n in range(len(records)):
        struct.pack_into("<q", block, n * 104 + 36, offsets[n] + len(block))
    end = table + count * 104
    data = bytearray(_splice(data, end, end, bytes(block)))
    struct.pack_into("<i", data, fields["exports_n"], count + len(records))
    data = bytes(data)

    def field(key):
        return struct.unpack_from("<i", data, _header_fields(models.Package.from_bytes(data))[key])[0]

    end = field("depends")                                    # one empty "depends" list for each new export
    for _ in range(count):
        end += 4 + 4 * struct.unpack_from("<i", data, end)[0]
    data = _splice(data, end, end, bytes(4 * len(records)))
    start, old = field("preload"), field("preload_n")         # and the longer load order
    data = bytearray(_splice(data, start, start + 4 * old, struct.pack(f"<{len(deps)}i", *deps)))
    struct.pack_into("<i", data, _header_fields(models.Package.from_bytes(bytes(data)))["preload_n"], len(deps))
    return bytes(data)
