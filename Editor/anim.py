"""Skeletons, animations and vertex weights from cooked UE 4.22 files. No dependencies."""
import math
import struct


# ---- skeleton --------------------------------------------------------------
def skeleton(pkg):
    """The reference skeleton in a SkeletalMesh or Skeleton package.

    -> [(bone name, parent index, (rotation quaternion, translation, scale))], parents before children.
    """
    for export in pkg.exports:
        if pkg.ref_name(export["class"]) not in ("SkeletalMesh", "Skeleton"):
            continue
        d, start, end = pkg.data, export["at"], export["at"] + export["size"]
        for at in range(start, end - 60):
            n = struct.unpack_from("<i", d, at)[0]
            if not 1 <= n <= 256 or at + 8 + n * 52 > end or struct.unpack_from("<i", d, at + 12)[0] != -1:
                continue
            poses = at + 4 + n * 12
            if struct.unpack_from("<i", d, poses)[0] != n:
                continue
            bones = []
            for i in range(n):
                name, _, parent = struct.unpack_from("<iii", d, at + 4 + i * 12)
                values = struct.unpack_from("<10f", d, poses + 4 + i * 40)
                length = sum(v * v for v in values[:4])
                if not (0 <= name < len(pkg.names) and (-1 if i == 0 else 0) <= parent < max(i, 1)
                        and abs(length - 1) < 0.01):
                    break
                bones.append((pkg.name_at(at + 4 + i * 12), parent, (values[:4], values[4:7], values[7:10])))
            if len(bones) == n:
                return bones
    return None


# ---- animation -------------------------------------------------------------
def sequence(pkg):
    """An AnimSequence -> {length, frames, tracks: {skeleton bone index: (rotations, translations, scales)}}."""
    export = next((e for e in pkg.exports if pkg.ref_name(e["class"]) == "AnimSequence"), None)
    if not export:
        return None
    props = pkg.props(export)
    d, at = pkg.data, pkg.at + 4 + 16 + 2 + 4           # guid flag, raw data guid, strip flags, "has data"
    encoding, translation_format, rotation_format, scale_format = d[at:at + 4]
    at += 4
    if encoding != 0 or translation_format != 0 or rotation_format != 1 or scale_format != 0:
        raise ValueError(f"animation compression {tuple(d[at - 4:at])} is not read yet")

    def ints():
        nonlocal at
        n = struct.unpack_from("<i", d, at)[0]
        values = struct.unpack_from(f"<{n}i", d, at + 4)
        at += 4 + n * 4
        return values

    offsets = ints()
    scale_offsets = ints()
    strip = struct.unpack_from("<i", d, at)[0]
    at += 8                                             # strip size, then an empty array
    bones = ints()
    _, _, frames, size = struct.unpack_from("<iiii", d, at)     # curve count, raw size, frames, stream size
    stream = at + 16

    def vectors(offset, count):
        return [struct.unpack_from("<3f", d, stream + offset + k * 12) for k in range(count)]

    tracks = {}
    for i, bone in enumerate(bones):
        move_at, moves, turn_at, turns = offsets[i * 4:i * 4 + 4]
        rotations = [(x, y, z, math.sqrt(max(0.0, 1 - x * x - y * y - z * z))) for x, y, z in vectors(turn_at, turns)]
        scales = []
        if scale_offsets and strip >= 2:
            where, count = scale_offsets[i * strip], scale_offsets[i * strip + 1]
            scales = vectors(where, count)
        tracks[bone] = (rotations, vectors(move_at, moves), scales)
    return {"length": props.get("SequenceLength") or 0.0, "frames": frames, "tracks": tracks}


def _sample(keys, place, rest, turn=False):
    """The value at place (0..1 through the animation) from evenly spaced keys."""
    if not keys:
        return rest
    position = place * (len(keys) - 1)
    low = int(position)
    high = min(low + 1, len(keys) - 1)
    mix = position - low
    a, b = keys[low], keys[high]
    if turn and sum(x * y for x, y in zip(a, b)) < 0:       # go the short way round
        b = tuple(-v for v in b)
    value = [x + (y - x) * mix for x, y in zip(a, b)]
    if turn:
        length = math.sqrt(sum(v * v for v in value)) or 1.0
        value = [v / length for v in value]
    return value


# ---- transforms: 3x4 matrices as 12 numbers, row by row --------------------
def matrix(rotation, translation, scale):
    x, y, z, w = rotation
    rows = ((1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)),
            (2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)),
            (2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)))
    return [v for r in range(3) for v in (rows[r][0] * scale[0], rows[r][1] * scale[1], rows[r][2] * scale[2],
                                          translation[r])]


def times(a, b):
    """First b, then a."""
    a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11 = a
    b0, b1, b2, b3, b4, b5, b6, b7, b8, b9, b10, b11 = b
    return [a0 * b0 + a1 * b4 + a2 * b8, a0 * b1 + a1 * b5 + a2 * b9,
            a0 * b2 + a1 * b6 + a2 * b10, a0 * b3 + a1 * b7 + a2 * b11 + a3,
            a4 * b0 + a5 * b4 + a6 * b8, a4 * b1 + a5 * b5 + a6 * b9,
            a4 * b2 + a5 * b6 + a6 * b10, a4 * b3 + a5 * b7 + a6 * b11 + a7,
            a8 * b0 + a9 * b4 + a10 * b8, a8 * b1 + a9 * b5 + a10 * b9,
            a8 * b2 + a9 * b6 + a10 * b10, a8 * b3 + a9 * b7 + a10 * b11 + a11]


def inverse(m):
    a, b, c, d, e, f, g, h, i = m[0], m[1], m[2], m[4], m[5], m[6], m[8], m[9], m[10]
    det = a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)
    if abs(det) < 1e-12:
        return [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0]
    r = [(e * i - f * h) / det, (c * h - b * i) / det, (b * f - c * e) / det,
         (f * g - d * i) / det, (a * i - c * g) / det, (c * d - a * f) / det,
         (d * h - e * g) / det, (b * g - a * h) / det, (a * e - b * d) / det]
    t = (m[3], m[7], m[11])
    return [v for k in range(3) for v in (r[k * 3], r[k * 3 + 1], r[k * 3 + 2],
                                          -(r[k * 3] * t[0] + r[k * 3 + 1] * t[1] + r[k * 3 + 2] * t[2]))]


def poses(bones, anim_bones, anim, count):
    """For count evenly spaced moments: each mesh bone's 3x4 matrix that carries a vertex along.

    bones: the mesh's skeleton; anim_bones: the skeleton the animation was made for (matched by name).
    """
    def pose(local):
        world = []
        for (_, parent, _), m in zip(bones, local):
            world.append(m if parent < 0 else times(world[parent], m))
        return world

    rest = [inverse(m) for m in pose([matrix(*transform) for _, _, transform in bones])]
    by_name = {bone[0]: i for i, bone in enumerate(anim_bones)}
    out = []
    for step in range(count):
        place = step / max(count - 1, 1)
        local = []
        for name, parent, (rotation, translation, scale) in bones:
            track = anim["tracks"].get(by_name.get(name))
            if track:
                rotation = _sample(track[0], place, rotation, True)
                translation = _sample(track[1], place, translation)
                scale = _sample(track[2], place, scale)
            local.append(matrix(rotation, translation, scale))
        out.append([times(world, back) for world, back in zip(pose(local), rest)])
    return out


# ---- which bones move which vertex -----------------------------------------
def sections(pkg, index_count, vertex_count, bone_count):
    """The render sections of a SkeletalMesh: material slot, triangles, and the bones its vertices refer to."""
    export = next(e for e in pkg.exports if pkg.ref_name(e["class"]) == "SkeletalMesh")
    d, start, end = pkg.data, export["at"], export["at"] + export["size"]
    found, next_index, next_vertex, at = [], 0, 0, start
    while next_index < index_count and at < end - 40:
        material, first, triangles, tangent, shadow, base, cloth, mapped = struct.unpack_from("<HIIIIIii", d, at)
        if (material < 64 and first == next_index and 0 < triangles <= (index_count - first) // 3
                and tangent in (0, 1) and shadow in (0, 1) and base == next_vertex and cloth == 0
                and 0 < mapped <= bone_count and at + 30 + mapped * 2 + 8 <= end):
            bone_map = struct.unpack_from(f"<{mapped}H", d, at + 30)
            vertices, influences = struct.unpack_from("<ii", d, at + 30 + mapped * 2)
            if max(bone_map) < bone_count and 0 < vertices <= vertex_count - base and 0 < influences <= 8:
                found.append({"material": material, "first": first, "count": triangles * 3,
                              "base": base, "vertices": vertices, "bones": bone_map})
                next_index += triangles * 3
                next_vertex += vertices
                at += 30 + mapped * 2
                continue
        at += 1
    return found if next_index == index_count else None


def weights(pkg, vertex_count, parts):
    """(bone indices, weights): four bytes of each per vertex, bones already as skeleton indices."""
    export = next(e for e in pkg.exports if pkg.ref_name(e["class"]) == "SkeletalMesh")
    d, at, end = pkg.data, export["at"], export["at"] + export["size"]
    head = struct.pack("<ii", 8, vertex_count)          # element size, count
    while True:
        at = d.find(head, at, end - vertex_count * 8)
        if at < 0:
            return None
        table = d[at + 8:at + 8 + vertex_count * 8]
        # the table of surface directions can pass for weights, so every weighted bone has to exist too
        if all(253 <= sum(table[v * 8 + 4:v * 8 + 8]) <= 257 for v in range(vertex_count)) and all(
                table[v * 8 + k] < len(part["bones"]) for part in parts
                for v in range(part["base"], part["base"] + part["vertices"]) for k in range(4) if table[v * 8 + 4 + k]):
            break
        at += 1
    bones, strength = bytearray(vertex_count * 4), bytearray(vertex_count * 4)
    for part in parts:
        for v in range(part["base"], part["base"] + part["vertices"]):
            for k in range(4):
                local, weight = table[v * 8 + k], table[v * 8 + 4 + k]
                strength[v * 4 + k] = weight
                bones[v * 4 + k] = part["bones"][local] if weight and local < len(part["bones"]) else 0
    return bytes(bones), bytes(strength)
