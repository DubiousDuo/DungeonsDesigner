"""Read the 3D objects the game places on top of a map's blocks (doors, portals, stalls, candles).

The files are cooked Unreal Engine 4.22 packages from your own extracted copy of the game:
each tile or prefab has a map file (<id>.umap) that lists placed objects, which point at
meshes, which point at materials, which point at textures. Only what the viewer needs is read:
where each mesh goes, its triangles, and one colour texture. Lights, particles, animation and
instanced foliage are left out.
"""
import colorsys
import functools
import math
import os
import re
import struct
import threading
import zlib
from array import array
from collections import OrderedDict
from pathlib import Path

import anim
from home import HOME


# structs stored as their own list of named properties
NESTED_STRUCTS = {"MaterialInstanceBasePropertyOverrides", "MaterialParameterInfo", "SingleAnimationPlayData", "RawDistributionFloat", "RawDistributionVector",
                  "DistributionLookupTable", "ParticleBurst", "ParticleSysParam"}


class Package:
    """Names, imports, exports and tagged properties of one cooked package."""

    def __init__(self, path):
        head = path.read_bytes()
        body = path.with_suffix(".uexp")
        self.path = path
        self._read(head + (body.read_bytes() if body.is_file() else b""))

    @classmethod
    def from_bytes(cls, data):
        """A package already in memory: the header file and the .uexp, joined."""
        pkg = cls.__new__(cls)
        pkg.path = Path("memory.umap")
        pkg._read(data)
        return pkg

    def _read(self, data):
        path = self.path
        self.data = data
        self.at = 4
        legacy = self.i32()
        self.at += 12                                   # ue3, ue4 and licensee versions
        self.at += 4 + max(0, struct.unpack_from("<i", self.data, self.at)[0]) * 20
        self.i32(); self.fstring(); self.i32()          # header size, folder, flags
        names_n, names_at = self.i32(), self.i32()
        self.at += 8                                    # gatherable text
        exports_n, exports_at, imports_n, imports_at = (self.i32() for _ in range(4))
        if legacy >= 0 or not 0 < names_n < 100000:
            raise ValueError(f"{path.name}: not a package this reader understands")
        self.at = names_at
        self.names = []
        for _ in range(names_n):
            self.names.append(self.fstring())
            self.at += 4
        self.imports = []
        for n in range(imports_n):
            at = imports_at + n * 28
            self.imports.append({"class": self.name_at(at + 8), "outer": struct.unpack_from("<i", self.data, at + 16)[0],
                                 "name": self.name_at(at + 20)})
        self.exports = []
        for n in range(exports_n):
            at = exports_at + n * 104
            cls, _, template, outer = struct.unpack_from("<iiii", self.data, at)
            size, start = struct.unpack_from("<qq", self.data, at + 28)
            self.exports.append({"class": cls, "template": template, "outer": outer,
                                 "name": self.name_at(at + 16), "size": size, "at": start})

    def i32(self):
        value = struct.unpack_from("<i", self.data, self.at)[0]
        self.at += 4
        return value

    def fstring(self):
        length = self.i32()
        size = -length * 2 if length < 0 else length
        raw = self.data[self.at:self.at + size]
        self.at += size
        return raw.decode("utf-16le" if length < 0 else "latin-1").rstrip("\0")

    def name_at(self, at):
        index, number = struct.unpack_from("<ii", self.data, at)
        if not 0 <= index < len(self.names):
            return "?"
        return self.names[index] + (f"_{number - 1}" if number else "")

    def ref_name(self, index):
        """A package index: negative is an import, positive an export, zero nothing."""
        if index < 0:
            return self.imports[-index - 1]["name"]
        return self.exports[index - 1]["name"] if index > 0 else None

    def package_of(self, index):
        """For an import: the /Game/... package it lives in."""
        while index < 0:
            item = self.imports[-index - 1]
            if not item["outer"]:
                return item["name"]
            index = item["outer"]
        return None

    def props(self, export):
        out, self.at = {}, export["at"]
        self._tags(out, export["at"] + export["size"])
        return out

    def _tags(self, out, end):
        d = self.data
        while self.at + 8 <= end:
            name = self.name_at(self.at)
            self.at += 8
            if name in ("None", "?"):
                return
            kind = self.name_at(self.at)
            self.at += 8
            size = self.i32()
            self.at += 4
            extra = None
            if kind == "StructProperty":
                extra = self.name_at(self.at)
                self.at += 24
            elif kind == "BoolProperty":
                extra = d[self.at]
                self.at += 1
            elif kind in ("ByteProperty", "EnumProperty", "ArrayProperty", "SetProperty"):
                extra = self.name_at(self.at)
                self.at += 8
            elif kind == "MapProperty":
                self.at += 16
            self.at += 1 + (16 if d[self.at] else 0)
            start = self.at
            if kind == "ObjectProperty":
                out[name] = self.i32()
            elif kind == "StructProperty" and extra in ("Vector", "Rotator"):
                out[name] = struct.unpack_from("<3f", d, start)
            elif kind == "StructProperty" and extra in ("LinearColor", "Vector4"):
                out[name] = struct.unpack_from("<4f", d, start)
            elif kind == "StructProperty" and extra == "Color":          # stored blue first
                out[name] = (d[start + 2], d[start + 1], d[start], d[start + 3])
            elif kind == "StructProperty" and extra in NESTED_STRUCTS:
                out[name] = {}
                self._tags(out[name], start + size)
            elif kind == "NameProperty":
                out[name] = self.name_at(start)
            elif kind == "FloatProperty":
                out[name] = struct.unpack_from("<f", d, start)[0]
            elif kind == "BoolProperty":
                out[name] = bool(extra)
            elif kind == "ArrayProperty" and extra == "FloatProperty":
                out[name] = list(struct.unpack_from(f"<{(size - 4) // 4}f", d, start + 4))
            elif kind == "IntProperty":
                out[name] = struct.unpack_from("<i", d, start)[0]
            elif kind == "ArrayProperty" and extra == "ObjectProperty":
                out[name] = list(struct.unpack_from(f"<{(size - 4) // 4}i", d, start + 4))
            elif kind == "ArrayProperty" and extra == "StructProperty":
                count = self.i32()
                self.at += 8 + 8 + 4 + 4 + 8 + 16 + 1       # one shared tag describes every element
                items = []
                for _ in range(count):
                    item = {}
                    self._tags(item, start + size)
                    items.append(item)
                out[name] = items
            elif kind == "ByteProperty" and size == 1:
                out[name] = d[start]
            elif kind in ("ByteProperty", "EnumProperty") and size == 8:
                out[name] = self.name_at(start)
            else:
                out[name] = None
            self.at = start + size


# ---- textures --------------------------------------------------------------
def _colours(a, b, four):
    def rgb(c):
        return ((c >> 11) * 255 // 31, ((c >> 5) & 63) * 255 // 63, (c & 31) * 255 // 31)
    x, y = rgb(a), rgb(b)
    if four or a > b:
        return [(*x, 255), (*y, 255), (*((2 * p + q) // 3 for p, q in zip(x, y)), 255),
                (*((p + 2 * q) // 3 for p, q in zip(x, y)), 255)]
    return [(*x, 255), (*y, 255), (*((p + q) // 2 for p, q in zip(x, y)), 255), (0, 0, 0, 0)]


def decode(kind, raw, width, height):
    """Pixel data -> RGBA bytes."""
    out = bytearray(width * height * 4)
    if kind in ("PF_B8G8R8A8", "PF_G8"):
        for i in range(width * height):
            if kind == "PF_G8":
                out[i * 4:i * 4 + 4] = bytes((raw[i], raw[i], raw[i], 255))
            else:
                b, g, r, a = raw[i * 4:i * 4 + 4]
                out[i * 4:i * 4 + 4] = bytes((r, g, b, a))
        return out
    size = {"PF_DXT1": 8, "PF_DXT5": 16}[kind]
    for block in range(((width + 3) // 4) * ((height + 3) // 4)):
        bx, by = block % ((width + 3) // 4) * 4, block // ((width + 3) // 4) * 4
        chunk = raw[block * size:(block + 1) * size]
        alphas = None
        if kind == "PF_DXT5":
            a0, a1 = chunk[0], chunk[1]
            steps = [a0, a1] + ([((7 - i) * a0 + i * a1) // 7 for i in range(1, 7)] if a0 > a1
                                else [((5 - i) * a0 + i * a1) // 5 for i in range(1, 5)] + [0, 255])
            bits = int.from_bytes(chunk[2:8], "little")
            alphas = [steps[(bits >> (3 * i)) & 7] for i in range(16)]
            chunk = chunk[8:]
        c0, c1, picks = struct.unpack("<HHI", chunk)
        table = _colours(c0, c1, kind == "PF_DXT5")
        for i in range(16):
            x, y = bx + i % 4, by + i // 4
            if x < width and y < height:
                r, g, b, a = table[(picks >> (2 * i)) & 3]
                out[(y * width + x) * 4:(y * width + x) * 4 + 4] = bytes((r, g, b, alphas[i] if alphas else a))
    return out


def png(width, height, rgba):
    def chunk(tag, body):
        return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag + body))
    rows = b"".join(b"\0" + bytes(rgba[y * width * 4:(y + 1) * width * 4]) for y in range(height))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows, 6)) + chunk(b"IEND", b""))


def texture_png(pkg):
    """A cooked Texture2D as a PNG, or None."""
    found = texture_pixels(pkg)
    return found and png(*found)


def texture_pixels(pkg, as_is=False):
    """(width, height, RGBA bytes) of the largest mip up to 512 pixels wide of a cooked Texture2D.
    "as_is" keeps the alpha, for pictures drawn flat on the screen."""
    export = next((e for e in pkg.exports if pkg.ref_name(e["class"]) == "Texture2D"), None)
    if not export:
        return None
    base = export["at"]
    found = re.search(rb"(....)(PF_[A-Za-z0-9_]+)\x00(....)(....)", pkg.data[base:base + export["size"]], re.S)
    if not found:
        return None
    kind = found[2].decode()
    mips = struct.unpack("<i", found[4])[0]
    at = base + found.end()
    bulk_file = pkg.path.with_suffix(".ubulk")
    bulk = bulk_file.read_bytes() if bulk_file.is_file() else b""
    used, best = 0, None
    for _ in range(min(mips, 16)):
        _, flags, _, stored = struct.unpack_from("<iiii", pkg.data, at)
        at += 24                                        # cooked flag, bulk flags, count, size, offset
        if flags & 0x100:
            raw = bulk[used:used + stored]
            used += stored
        else:
            raw = pkg.data[at:at + stored]
            at += stored
        width, height = struct.unpack_from("<ii", pkg.data, at)
        at += 12                                        # width, height, depth
        if best is None and width <= 512 and height <= 512 and raw:
            best = (width, height, raw)
    if best is None or kind not in ("PF_DXT1", "PF_DXT5", "PF_B8G8R8A8", "PF_G8"):
        return None
    width, height, raw = best
    pixels = decode(kind, raw, width, height)
    # Alpha is often something other than see-through-ness; keep it only when it looks like a cut-out.
    alpha = pixels[3::4]
    if not as_is and sum(1 for a in alpha if 16 < a < 240) > len(alpha) // 20:
        pixels[3::4] = b"\xff" * len(alpha)
    return width, height, pixels


# ---- meshes ----------------------------------------------------------------
def mesh(pkg):
    """Triangles of a cooked StaticMesh or SkeletalMesh: positions, texture coordinates and sections."""
    export = next(e for e in pkg.exports if pkg.ref_name(e["class"]) in ("StaticMesh", "SkeletalMesh"))
    skeletal = pkg.ref_name(export["class"]) == "SkeletalMesh"
    d, start, end = pkg.data, export["at"], export["at"] + export["size"]
    # the vertex positions: stride 12, count, element size 12, count, data
    at = start
    while True:
        at = d.find(struct.pack("<i", 12), at, end)
        if at < 0:
            raise ValueError("no vertex positions found")
        _, count, size, again = struct.unpack_from("<iiii", d, at)
        if size == 12 and count == again and 3 <= count < 300000 and at + 16 + count * 12 < end:
            break
        at += 1
    positions_at, after = at, at + 16 + count * 12
    flat = struct.unpack_from(f"<{count * 3}f", d, at + 16)
    # texture coordinates follow the tangents
    uvs = [0.0] * (count * 2)
    for probe in range(after, min(after + 64, end - 24)):
        layers, verts, full, precise, tangent, n = struct.unpack_from("<iiiiii", d, probe)
        if 1 <= layers <= 8 and verts == count == n and full in (0, 1) and precise in (0, 1) and tangent in (8, 16):
            uv = probe + 24 + tangent * count
            size, total = struct.unpack_from("<ii", d, uv)
            if size in (4, 8) and total == count * layers:
                code = "e" if size == 4 else "f"
                for v in range(count):
                    uvs[v * 2:v * 2 + 2] = struct.unpack_from(f"<2{code}", d, uv + 8 + v * layers * size)
                after = uv + 8 + total * size
                break

    def indices_at(at, width, length):
        values = struct.unpack_from(f"<{length // width}{'H' if width == 2 else 'I'}", d, at)
        return list(values) if len(values) % 3 == 0 and max(values) < count else None

    indices = None
    if skeletal:        # stored before the positions: byte width, element size, count
        for probe in range(positions_at - 9, start, -1):
            width = d[probe]
            if width in (2, 4) and struct.unpack_from("<i", d, probe + 1)[0] == width:
                length = struct.unpack_from("<i", d, probe + 5)[0]
                if 0 < length < 600000 and probe + 9 + length * width <= positions_at:
                    indices = indices_at(probe + 9, width, length * width)
                    if indices:
                        break
    else:               # stored after the vertex data: "is 32 bit", element size 1, byte count
        for probe in range(after, end - 12):
            wide, size, length = struct.unpack_from("<iii", d, probe)
            if wide in (0, 1) and size == 1 and 0 < length <= end - probe - 12:
                width = 4 if wide else 2
                if length % width == 0:
                    indices = indices_at(probe + 12, width, length)
                    if indices:
                        break
    if not indices:
        raise ValueError("no triangle list found")

    # which material each run of triangles uses
    sections = [(0, 0, len(indices))]
    if not skeletal:
        for probe in range(positions_at - 32, start, -1):
            n = struct.unpack_from("<i", d, probe)[0]
            if not 1 <= n <= 32 or probe + 4 + n * 28 > positions_at:
                continue
            rows = [struct.unpack_from("<7i", d, probe + 4 + i * 28) for i in range(n)]
            next_index, fits = 0, True
            for material, first, triangles, low, high, collide, shadow in rows:
                fits = (fits and 0 <= material < 64 and first == next_index and triangles > 0
                        and 0 <= low <= high < count and collide in (0, 1) and shadow in (0, 1))
                next_index += triangles * 3
            if fits and next_index == len(indices):
                sections = [(r[0], r[1], r[2] * 3) for r in rows]
                break

    if skeletal:
        materials = [-(i + 1) for i, item in enumerate(pkg.imports) if item["class"].startswith("Material")]
        # the mesh lists its materials slot by slot near its start, which needn't be the order they are imported in
        def listed(index):
            at = d.find(struct.pack("<i", index), start, end)
            return at if at >= 0 else end
        materials.sort(key=listed)
        bones = anim.skeleton(pkg)
        parts = bones and len(materials) > 1 and anim.sections(pkg, len(indices), count, len(bones))
        if parts:
            sections = [(p["material"], p["first"], p["count"]) for p in parts]
    else:
        materials = [m.get("MaterialInterface", 0) for m in pkg.props(export).get("StaticMaterials", [])]
    return {"positions": flat, "uvs": uvs, "indices": indices, "sections": sections,
            "materials": [pkg.package_of(m) if m < 0 else None for m in materials]}


# ---- placing ---------------------------------------------------------------
def waits(mesh, clip):
    """Whether a model's assigned animation is something the game plays on cue, not all the time."""
    return bool(ONE_OFF.search(clip) or (TRIGGERED.search(mesh) and not ALWAYS_MOVING.search(clip)))


# A flower stem's green is worked out inside its material, which cooking leaves unreadable: judged from the game.
STEM_GREEN = (0.36, 0.56, 0.18)


def encoded(light):
    """An amount of light (0-1, may overshoot) as the 0-255 value a picture stores."""
    return round(min(max(light, 0.0), 1.0) ** (1 / 2.2) * 255)


# This one draws stone brick but names the totem's glow map, which would stamp the totem's symbol on the stones
# around the Adventure Hub. The game shows none there.
GLOW_DOES_NOT_FIT = {"MI_RewardsTotem_2"}


# Effects the game lights when there is a reason to; shown anyway, as you would see them then. The Adventure
# Hub's beam and motes mean it has a reward to collect.
SHOWN_THOUGH_OFF = {"P_AdventureHub_GodRay"}

# The water in the open barrels is Unreal's own flat square, which the game files don't include.
ENGINE_PLANE = "/Engine/BasicShapes/Plane"
WATER_SQUARE = {"positions": [-50.0, -50.0, 0.0, 50.0, -50.0, 0.0, 50.0, 50.0, 0.0, -50.0, 50.0, 0.0],
                "uvs": [0.0, 0.0, 1.0, 0.0, 1.0, 1.0, 0.0, 1.0], "indices": [0, 1, 2, 0, 2, 3],
                "sections": [(0, 0, 6)], "materials": [None]}

# one component that draws the same mesh many times, such as a patch of flowers
INSTANCED = ("InstancedStaticMeshComponent", "HierarchicalInstancedStaticMeshComponent")


def instances(pkg, export):
    """Where an instanced component puts each copy: one 4x4 matrix each, as Unreal writes it (rows)."""
    return instance_array(pkg, export)[1]


def instance_array(pkg, export):
    """(where in the file that list starts, at its size, or None; the matrices)."""
    out = {}
    pkg.at = export["at"]
    pkg._tags(out, export["at"] + export["size"])                  # the copies follow the named settings
    d, end = pkg.data, export["at"] + export["size"]
    for at in range(pkg.at, end - 8):
        size, count = struct.unpack_from("<ii", d, at)
        if size != 64 or not 0 <= count <= (end - at - 8) // 64:    # "64 bytes each, this many"
            continue
        found = [struct.unpack_from("<16f", d, at + 8 + i * 64) for i in range(count)]
        if all(m[3] == m[7] == m[11] == 0 and m[15] == 1 for m in found):
            return at, found
    return None, []


def split_copies(part, copies, number):
    """One part for each copy an instanced component placed, so that each can be moved by itself."""
    n = len(copies)
    verts = len(part["positions"]) // 3 // n
    uvs, order = len(part["uvs"]) // n, len(part["indices"]) // n
    for i in range(n):
        yield {**part, "copy": f"{number}.{i}",
               "positions": part["positions"][i * verts * 3:(i + 1) * verts * 3],
               "uvs": part["uvs"][i * uvs:(i + 1) * uvs],
               "indices": [v - i * verts for v in part["indices"][i * order:(i + 1) * order]]}


# the camp's waterfall scrolls its ripple picture, one picture a block; judged by eye, not read from the game
FALL_SPEED = 0.75
FALL_COLOUR = (24, 154, 176)


def flow_uvs(positions, uvs, indices):
    """Lay a water picture on falling water, one picture a block, so that sliding it down the picture's height
    moves it downhill on every face. The model's own layout is made for the game's material, not for this."""
    out = list(uvs)
    points = [positions[i * 3:i * 3 + 3] for i in sorted(set(indices))]
    height = sum(p[1] for p in points) / len(points)
    upper, lower = [p for p in points if p[1] >= height], [p for p in points if p[1] < height] or points
    # which way the water runs over level ground: from where it is high towards where it is low
    run = [sum(p[k] for p in lower) / len(lower) - sum(p[k] for p in upper) / len(upper) for k in (0, 2)]
    level = (math.copysign(1, run[0]), 0, 0) if abs(run[0]) > abs(run[1]) else (0, 0, math.copysign(1, run[1]))
    for t in range(0, len(indices), 3):
        corners = indices[t:t + 3]
        a, b, c = (positions[i * 3:i * 3 + 3] for i in corners)
        u, v = [b[k] - a[k] for k in range(3)], [c[k] - a[k] for k in range(3)]
        normal = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        length = math.hypot(*normal) or 1.0
        normal = [n / length for n in normal]
        down = [(-1 if k == 1 else 0) + normal[1] * normal[k] for k in range(3)]    # straight down, along the face
        steep = math.hypot(*down)
        down = [d / steep for d in down] if steep > 0.05 else list(level)
        side = (normal[1] * down[2] - normal[2] * down[1], normal[2] * down[0] - normal[0] * down[2],
                normal[0] * down[1] - normal[1] * down[0])
        for i in corners:
            point = positions[i * 3:i * 3 + 3]
            out[i * 2] = sum(point[k] * side[k] for k in range(3))
            out[i * 2 + 1] = sum(point[k] * down[k] for k in range(3))
    return out


def copied(point, matrix):
    x, y, z = point
    return tuple(x * matrix[i] + y * matrix[4 + i] + z * matrix[8 + i] + matrix[12 + i] for i in range(3))


@functools.lru_cache(maxsize=4096)
def axes_of(pitch, yaw, roll):
    """The three axes of an Unreal rotation, given in degrees."""
    pitch, yaw, roll = math.radians(pitch), math.radians(yaw), math.radians(roll)
    cp, sp, cy, sy, cr, sr = math.cos(pitch), math.sin(pitch), math.cos(yaw), math.sin(yaw), math.cos(roll), math.sin(roll)
    return ((cp * cy, cp * sy, sp),
            (sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp),
            (-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp))


def place_all(points, transform):
    """Apply an Unreal relative transform (scale, then roll/pitch/yaw, then move) to points."""
    (lx, ly, lz), rotation, (sx, sy, sz) = transform
    (ax, ay, az), (bx, by, bz), (cx, cy, cz) = axes_of(*rotation)
    return [(x * ax + y * bx + z * cx + lx, x * ay + y * by + z * cy + ly, x * az + y * bz + z * cz + lz)
            for x, y, z in [(x * sx, y * sy, z * sz) for x, y, z in points]]


def place(point, transform):
    return place_all((point,), transform)[0]


# see-through materials with these in their name (or their mesh's) are effects; chains and glass are not
EFFECT_NAMES = re.compile(r"depth|halo|fog|mist|cloud|shaft|windowray|portalray|shadow|streak|^pp_", re.I)


# Pieces the devkit makes: no blocks, only objects. "group" is the object group the piece is listed in, "size" its
# box and "y" how many levels of the box are under the ground. "map" and "changes" are only what the viewer draws
# for it: that map, altered as (export, what owns it, property, value). What the game gets is in fixes.py.
MADE = {"devkit_fire": {"map": "ppe_prop_house_a002", "group": "PPExtended", "size": [1, 2, 1], "y": 0, "changes": [
    ("DefaultSceneRoot", "BP_FireWall12", "RelativeLocation", (50.0, 50.0, 0.0)),
    ("SM_FireBlock", "BP_FireWall12", "RelativeScale3D", (0.8, 0.8, 0.8)),
    ("P_Fire_Sparks", "BP_FireWall12", "Template", 0),
    ("PS_Smoke", "P_Smoke_Torch11", "Template", 0)]}}

# flame strips: the models that use them are stretched, so their shape says nothing about the frame size
FLAME_SHEETS = re.compile(r"T_(FireBlock1x1|VoidFlames)")


GLOW_PICTURE = re.compile(r"(_e|emissive)\d*$", re.I)
GLOW_COLOUR = re.compile(r"colou?r multiply|emissive ?colou?r", re.I)


# things that should move only when asked, and the animation that opens each
OPENING = {"SK_Tower_MainDoor_L": "SK_Tower_MainDoor_L_Anim", "SK_Tower_MainDoor_R": "SK_Tower_MainDoor_R_Anim",
           "SK_RewardChest": "RewardChest_Opening", "SK_Lever": "Lever_Animations",
           "SM_WoodenDrawBridge": "WoodenDrawBridge_Opening", "SK_StorageChest": "LargeBoxChestAnimations"}
ANIMATION_FPS = 30
# masked materials whose textures use transparency for something else: here, where the metal trim shines
ALPHA_IS_NOT_A_CUTOUT = {"M_RewardChest"}
# motion that must wait to be asked for: anything that happens once, and whatever opens, shuts or springs
ONE_OFF = re.compile(r"open|close(?!d)|intro|fallapart|attack|gethit", re.I)
TRIGGERED = re.compile(r"door|gate|chest|bridge|lever|barricade|cage|trap", re.I)
ALWAYS_MOVING = re.compile(r"idle|swing|wind", re.I)


def carrier(pkg, actor):
    """The actor this one hangs from, as the map table's sheet hangs from the table, or itself."""
    for _ in range(8):
        root = pkg.props(pkg.exports[actor - 1]).get("RootComponent") if actor > 0 else None
        parent = pkg.props(pkg.exports[root - 1]).get("AttachParent") if root and root > 0 else None
        if not parent or parent <= 0:
            break
        actor = pkg.exports[parent - 1]["outer"]
    return actor


def all_in_blocks(chain, points):
    """A component's own points, in the map's blocks: one flat list of numbers."""
    for transform in chain:
        points = place_all(points, transform)
    return [v for x, y, z in points for v in (x / 100, z / 100, y / 100)]     # Unreal Z is height


def in_blocks(chain, point):
    return tuple(all_in_blocks(chain, (point,)))


SCENES_KEPT = 12_000_000                    # how many numbers of already read maps to keep, about 80 MB


def size_of(parts):
    return sum(len(part.get(name) or ()) for part in parts for name in ("positions", "uvs", "indices")) + 1


class Library:
    """Finds packages by their game path and remembers what has been read."""

    def __init__(self, content):
        self.content = Path(content)
        self.maps, self.made = None, {}
        self.packages, self.meshes, self.textures, self.colour_of, self.blends = {}, {}, {}, {}, {}
        self.glows = {}
        self.shines = {}
        self.systems = {}
        self.skins, self.sequences, self.animations, self.files = {}, {}, {}, None
        self.problems = []
        self.index_lock = threading.Lock()
        self.above, self.parents, self.paints, self.holes = {}, {}, {}, {}
        self.scenes, self.scene_numbers = OrderedDict(), 0      # (piece, group) -> its parts, and how much that is

    def index(self):
        """Note where every map and asset file is, in one walk over the files. Kept until the kit closes."""
        with self.index_lock:
            if self.files is not None:
                return
            maps, files, blueprints = {}, {}, []

            def look(folder, inside):
                """Note the files of a folder; gives back its subfolders."""
                below = []
                with os.scandir(folder) as entries:
                    for entry in entries:
                        name = entry.name
                        if entry.is_dir():
                            below.append((entry.path, inside + name + "/"))
                        elif name[-7:].lower() == ".uasset":
                            files.setdefault(name[:-7].lower(), "/Game/" + inside + name[:-7])
                            if name[:3].lower() == "bp_":
                                blueprints.append(inside + name[:-7])
                        elif name[-5:].lower() == ".umap":
                            maps.setdefault(name[:-5].lower(), []).append(Path(entry.path))
                return below

            # The first file of a name is the one that counts, so the order matters: a folder's subfolders are noted
            # together, and the last of them is gone into first.
            waiting = [look(self.content, "")]
            while waiting:
                waiting += [look(*folder) for folder in waiting.pop()]
            blueprints.sort(key=lambda path: (path + ".uasset").lower().split("/"))
            self.maps, self.blueprints, self.files = maps, blueprints, files

    def package(self, game_path):
        if game_path not in self.packages:
            found = None
            if game_path and game_path.startswith("/Game/"):
                for suffix in (".uasset", ".umap"):
                    file = self.content / (game_path[6:] + suffix)
                    if file.is_file():
                        found = Package(file)
                        break
            self.packages[game_path] = found
        return self.packages[game_path]

    def map_for(self, piece, group=""):
        if self.maps is None:
            self.index()
        if piece.lower() in MADE:
            return self.made_map(piece.lower(), group)
        found = self.maps.get(piece.lower(), [])
        # the same tile name can exist in two levels: take the one in this level's folder
        plain = lambda name: name.lower().replace("_", "")
        return next((f for f in found if plain(f.parent.parent.name) == plain(group)), found[0] if found else None)

    def made_map(self, piece, group=""):
        """The changed map of a devkit-made piece, written to Builds/made (it is game data: not for sharing)."""
        import mapedit
        if piece not in self.made:
            source = self.map_for(MADE[piece]["map"], group)
            if not source:
                return None
            folder = HOME / "Builds" / "made"
            folder.mkdir(parents=True, exist_ok=True)
            name = piece
            head, body = mapedit.changed(source, MADE[piece]["changes"], name)
            (folder / f"{name}.umap").write_bytes(head)
            (folder / f"{name}.uexp").write_bytes(body)
            self.made[piece] = folder / f"{name}.umap"
        return self.made[piece]

    def merged(self, pkg, export, depth=0):
        """A component's properties, filled in from the blueprint it was made from."""
        values, index = {}, export["template"]
        if depth < 6 and index:
            if index > 0:
                parent, source = pkg, pkg.exports[index - 1]
            else:
                parent = self.package(pkg.package_of(index))
                item = pkg.imports[-index - 1]
                owner = pkg.ref_name(item["outer"])
                source = parent and next((e for e in parent.exports
                                          if e["name"] == item["name"] and parent.ref_name(e["outer"]) == owner), None)
            if source and index > 0:
                values = self.merged(parent, source, depth + 1)
            elif source:                                 # a blueprint's own part: the same for everything made from it
                key = (parent.path, source["at"], depth)
                if key not in self.above:
                    self.above[key] = self.merged(parent, source, depth + 1)
                values = dict(self.above[key])
        for key, value in pkg.props(export).items():
            if key in ("StaticMesh", "SkeletalMesh"):
                values["mesh"] = pkg.package_of(value) if value < 0 else None
            elif key == "OverrideMaterials":
                values[key] = [pkg.package_of(m) if m < 0 else None for m in value]
            elif key == "Template" and isinstance(value, int):
                values["system"] = pkg.package_of(value) if value < 0 else None
            elif key == "AnimationData" and value:
                chosen = value.get("AnimToPlay") or 0
                if chosen < 0:
                    values["anim"] = pkg.package_of(chosen)
            elif key == "AttachParent":
                if export["outer"] > 0:                  # only meaningful inside the map itself
                    values[key] = (pkg, value)
            elif value is not None:
                values[key] = value
        return values

    def colour_texture(self, material, depth=0):
        """The texture that gives a material its colour, as a key into self.textures."""
        if material in self.colour_of:
            return self.colour_of[material]
        key, pkg = None, self.package(material)
        if pkg and depth < 4:
            names = [(-(i + 1), item) for i, item in enumerate(pkg.imports) if item["class"] == "Texture2D"]
            skip = re.compile(r"(_n|_e|_r|_m|_s|_ao|_normal|flatnormal|defaultnormal|emissive|rough|mask|noise|flat)\d*$", re.I)
            wanted = sorted((i for i, item in names if not skip.search(item["name"])),
                            key=lambda i: not pkg.ref_name(i).startswith("T_"))
            for index in wanted:
                path = pkg.package_of(index)
                if path not in self.textures:
                    texture = self.package(path)
                    image = texture and texture_png(texture)
                    if not image:
                        continue
                    self.textures[path] = image
                key = path
                break
            if key is None:                              # ask the parent material
                parent = next((-(i + 1) for i, item in enumerate(pkg.imports)
                               if item["class"].startswith("Material") and item["name"] != pkg.path.stem), None)
                if parent:
                    key = self.colour_texture(pkg.package_of(parent), depth + 1)
        self.colour_of[material] = key
        return key

    def parent_of(self, material):
        """A material instance's parent and the settings it changes, or (None, {})."""
        if material not in self.parents:
            self.parents[material] = self._parent_of(material)
        return self.parents[material]

    def _parent_of(self, material):
        pkg = self.package(material)
        export = next((e for e in pkg.exports if pkg.ref_name(e["class"]) == "MaterialInstanceConstant"),
                      None) if pkg else None
        stored = pkg.props(export) if export else {}
        parent = stored.get("Parent")
        if not parent or parent >= 0:
            return None, {}
        values = {}
        for kind in ("VectorParameterValues", "ScalarParameterValues", "TextureParameterValues"):
            for item in stored.get(kind) or []:
                value = item["ParameterValue"]
                if kind == "TextureParameterValues":
                    value = pkg.package_of(value) if value < 0 else None
                values[item["ParameterInfo"]["Name"]] = value
        return pkg.package_of(parent), values

    def chalk(self, material):
        """The glow of the Tower's chalk drawings: their own picture, recoloured as the material does it."""
        parent, values = self.parent_of(material)
        if not parent or not parent.endswith("/M_New_UVPaint") or not values.get("Diffuse"):
            return None
        picture = self.package(values["Diffuse"])
        if not picture:
            return None
        width, height, pixels = texture_pixels(picture)
        shift = values.get("Hue Shift", 0.0)
        for at in range(0, len(pixels), 4):
            hue, light, colour = colorsys.rgb_to_hsv(*(pixels[at + c] / 255 for c in range(3)))
            turned = colorsys.hsv_to_rgb((hue - shift) % 1, min(1.0, light * 1.2), colour)
            pixels[at:at + 4] = bytes([round(c * 255) for c in turned] + [255])
        key = material + "!glow"
        self.textures[key] = png(width, height, pixels)
        return key

    def falling_water(self, master):
        """The picture for falling water: the ripple mask's streaks on the colour the camp's waterfall shows.

        The game gets that colour from its lighting, which the viewer only imitates, so it is matched by eye
        to a picture taken in game rather than read from the material."""
        key = master + "!falling"
        if key not in self.textures:
            mask = self.colour_texture(master)
            if not mask:
                return None
            width, height, pixels = texture_pixels(self.package(mask))
            for at in range(0, len(pixels), 4):
                streak = pixels[at + 1] / 255 * 0.6 + pixels[at + 2] / 255 * 0.3
                pixels[at:at + 4] = bytes([round(c + (235 - c) * streak) for c in FALL_COLOUR] + [255])
            self.textures[key] = png(width, height, pixels)
        return key

    def painted(self, material):
        """The picture of a flower, book or barrel of water, whose material mixes its own colours from a mask,
        as a key into self.textures. None for every other material."""
        if material not in self.paints:
            self.paints[material] = self._painted(material)
        return self.paints[material]

    def _painted(self, material):
        parent, _ = self.parent_of(material)
        if parent and parent.endswith("/M_WaterPlane_Master"):
            return self.falling_water(parent)
        name, pkg = material.rsplit("/", 1)[-1], self.package(material)
        export = next((e for e in pkg.exports if pkg.ref_name(e["class"]).startswith("Material")), None) if pkg else None
        if not export:
            return None
        key = material + "!painted"
        if key in self.textures:
            return key
        if name == "M_Book_Blank":                       # red, green and blue of the mask are three parts of a book
            mask = self.colour_texture(material)
            if not mask:
                return None
            colours = self.defaults(pkg)
            width, height, pixels = texture_pixels(self.package(mask))
            for at in range(0, len(pixels), 4):
                red, green, blue, written = (pixels[at + i] / 255 for i in range(4))
                colour = [colours["Red-Base"][c] * red + colours["Green-Corners"][c] * green
                          + colours["Blue-SecColor"][c] * blue for c in range(3)]
                if written:                              # the pages: the mask's own greys, printed
                    colour = [colour[c] * (1 - written) + pixels[at + c] / 255 * colours["Alpha-Print"][c] * written
                              for c in range(3)]
                pixels[at:at + 4] = bytes([encoded(c) for c in colour] + [255])
        elif name == "M_WaterPlane_Master":              # still water: its deep colour with the ripple lines
            mask = self.colour_texture(material)
            if not mask:
                return None
            deep = self.defaults(pkg)["DeepColor"]
            width, height, pixels = texture_pixels(self.package(mask))
            for at in range(0, len(pixels), 4):              # green: ripple lines, blue: specks of foam
                line = pixels[at + 1] / 255 * 0.25 + pixels[at + 2] / 255 * 0.5
                pixels[at:at + 4] = bytes([encoded(deep[c] + line) for c in range(3)] + [255])
        elif name == "M_FlowerRoot":                     # a greyscale ramp
            mask = self.colour_texture(material)
            if not mask:
                return None
            width, height, pixels = texture_pixels(self.package(mask))
            for at in range(0, len(pixels), 4):
                shade = pixels[at] / 255
                pixels[at:at + 4] = bytes([encoded(c * shade ** 2.2) for c in STEM_GREEN] + [255])
        else:
            stored = pkg.props(export)
            parent = stored.get("Parent")
            if not parent or parent >= 0 or pkg.package_of(parent).rsplit("/", 1)[-1] != "M_Flower":
                return None
            values = {item["ParameterInfo"]["Name"]: item["ParameterValue"]
                      for kind in ("VectorParameterValues", "ScalarParameterValues") for item in stored.get(kind) or []}
            mask = self.colour_texture(material)
            if not mask or "Red" not in values or "Green" not in values:
                return None
            width, height, source = texture_pixels(self.package(mask))
            across, down = (round(values.get(f"Offset_{axis}", 0.0) * size)     # which flower on the sheet
                            for axis, size in (("X", width), ("Y", height)))
            pixels = bytearray(len(source))
            for y in range(height):
                for x in range(width):
                    at = (((y + down) % height) * width + (x + across) % width) * 4
                    red, green = (source[at] / 255) ** 2.2, (source[at + 1] / 255) ** 2.2
                    colour = [encoded(values["Red"][c] * red + values["Green"][c] * green) for c in range(3)]
                    pixels[(y * width + x) * 4:(y * width + x + 1) * 4] = bytes(colour + [source[at + 3]])
        self.textures[key] = png(width, height, pixels)
        return key

    def blend_mode(self, material, depth=0):
        """How the material's base blends: BLEND_Masked, BLEND_Translucent... (None means solid)."""
        pkg = self.package(material)
        for export in (pkg.exports if pkg and depth < 6 else []):
            kind = pkg.ref_name(export["class"])
            if kind == "Material":
                return pkg.props(export).get("BlendMode")
            if kind == "MaterialInstanceConstant":
                parent = pkg.props(export).get("Parent")
                if parent and parent < 0:
                    return self.blend_mode(pkg.package_of(parent), depth + 1)
        return None

    def cuts_out(self, material, depth=0):
        """Whether see-through texels of this material's texture are really holes in the model."""
        if (material, depth) not in self.holes:
            self.holes[material, depth] = self._cuts_out(material, depth)
        return self.holes[material, depth]

    def _cuts_out(self, material, depth):
        pkg = self.package(material)
        for export in (pkg.exports if pkg and depth < 6 else []):
            kind = pkg.ref_name(export["class"])
            if kind == "Material":
                if material.rsplit("/", 1)[-1] in ALPHA_IS_NOT_A_CUTOUT:
                    return False
                return pkg.props(export).get("BlendMode") not in (None, "BLEND_Opaque")    # solid ignores alpha
            if kind == "MaterialInstanceConstant":
                props = pkg.props(export)
                override = props.get("BasePropertyOverrides") or {}
                parent = props.get("Parent")
                if not parent or parent >= 0:
                    return True
                above = pkg.package_of(parent)
                if above.rsplit("/", 1)[-1] in ALPHA_IS_NOT_A_CUTOUT:
                    return False
                if override.get("bOverride_BlendMode"):
                    return override.get("BlendMode") not in (None, "BLEND_Opaque")
                return self.cuts_out(above, depth + 1)
        return True

    def without_holes(self, key):
        """The same texture with every texel solid, as another key into self.textures."""
        solid = key + "!solid"
        if solid not in self.textures:
            width, height, pixels = texture_pixels(self.package(key))
            pixels[3::4] = b"\xff" * (len(pixels) // 4)
            self.textures[solid] = png(width, height, pixels)
        return solid

    def is_effect(self, material, mesh_name):
        """Glows, fog, fake depth and light shafts: the game blends these in, they are not objects."""
        if material not in self.blends:
            self.blends[material] = self.blend_mode(material)
        blend = self.blends[material]
        if blend == "BLEND_Additive":
            return True
        return blend == "BLEND_Translucent" and bool(EFFECT_NAMES.search(f"{material.rsplit('/', 1)[-1]} {mesh_name}"))

    def strip_frames(self, key, positions, uvs, indices):
        """How many animation frames are stacked in this texture, judged by how the model is mapped onto it.

        1 means an ordinary texture. Frames are only looked for in textures at least three times taller than wide.
        """
        width, height = struct.unpack(">II", self.textures[key][16:24])
        if height < width * 3:
            return 1
        if FLAME_SHEETS.search(key):             # their material fixes the frame: two 16-pixel flames side by side
            return height // (width // 2)
        shapes = []                              # for each triangle: how tall a frame would make its pixels square
        for t in range(0, len(indices), 3):
            a, b, c = indices[t:t + 3]
            du1, dv1 = uvs[b * 2] - uvs[a * 2], uvs[b * 2 + 1] - uvs[a * 2 + 1]
            du2, dv2 = uvs[c * 2] - uvs[a * 2], uvs[c * 2 + 1] - uvs[a * 2 + 1]
            det = du1 * dv2 - du2 * dv1
            if abs(det) < 1e-9:
                continue
            e1 = [positions[b * 3 + i] - positions[a * 3 + i] for i in range(3)]
            e2 = [positions[c * 3 + i] - positions[a * 3 + i] for i in range(3)]
            along_u = sum(((e1[i] * dv2 - e2[i] * dv1) / det) ** 2 for i in range(3)) ** 0.5
            along_v = sum(((e2[i] * du1 - e1[i] * du2) / det) ** 2 for i in range(3)) ** 0.5
            if along_u > 1e-6 and along_v > 1e-6:
                shapes.append(width * along_v / along_u)
        if not shapes:
            return 1
        typical = sorted(shapes)[len(shapes) // 2]
        frame = min((width / 2, width, width * 2, height), key=lambda h: abs(math.log(typical / h)))
        return max(1, round(height / frame))

    def chain(self, material):
        """The material and its parents, nearest first: (path, package, properties)."""
        for _ in range(6):
            pkg = self.package(material)
            export = next((e for e in pkg.exports if pkg.ref_name(e["class"]) in
                           ("Material", "MaterialInstanceConstant")), None) if pkg else None
            if not export:
                return
            props = pkg.props(export)
            yield material, pkg, props
            parent = props.get("Parent")
            if not (parent and parent < 0):
                return
            material = pkg.package_of(parent)

    def defaults(self, pkg):
        """The values a material's own settings start with, by name."""
        found = {}
        for export in pkg.exports:
            if pkg.ref_name(export["class"]) in ("MaterialExpressionVectorParameter",
                                                 "MaterialExpressionScalarParameter"):
                values = pkg.props(export)
                name = values.get("ParameterName")
                if name:
                    found[name] = values.get("DefaultValue", 0.0)
        return found

    def picture(self, path):
        """A texture's own pixels as a key into self.textures, or None."""
        if path and path not in self.textures:
            pkg = self.package(path)
            image = pkg and texture_png(pkg)
            if image:
                self.textures[path] = image
        return path if path in self.textures else None

    def shine(self, material):
        """The glint that sweeps across the chests, as its material sets it up, or None for everything else."""
        if material not in self.shines:
            found, pkg = None, self.package(material)
            export = next((e for e in pkg.exports if pkg.ref_name(e["class"]) == "MaterialInstanceConstant"),
                          None) if pkg else None
            stored = pkg.props(export) if export else {}
            parent = stored.get("Parent")
            if parent and parent < 0 and pkg.package_of(parent).rsplit("/", 1)[-1] == "M_RewardChest":
                values = self.defaults(self.package(pkg.package_of(parent)))
                for kind in ("VectorParameterValues", "ScalarParameterValues", "TextureParameterValues"):
                    for item in stored.get(kind) or []:
                        values[item["ParameterInfo"]["Name"]] = item["ParameterValue"]
                trim = values.get("Specular")            # where on the chest it shows
                mask = self.picture(pkg.package_of(trim)) if isinstance(trim, int) and trim < 0 else None
                colour = values.get("ShineColor")
                if mask and colour:
                    found = {"mask": mask, "speed": values.get("SpeedX", -0.5),
                             "colour": [c * values.get("Shine", 0.4) for c in colour[:3]]}
            self.shines[material] = found
        return self.shines[material]

    def blueprint_idle(self, world, export):
        """The idle animation an actor's blueprint starts by itself, for a model the map gives none."""
        actor = world.exports[export["outer"] - 1] if export["outer"] > 0 else None
        if not actor or actor["class"] >= 0:
            return None
        blueprint = self.package(world.package_of(actor["class"]))
        if not blueprint:
            return None
        found = [blueprint.package_of(-(i + 1)) for i, item in enumerate(blueprint.imports)
                 if item["class"] == "AnimSequence" and item["name"].lower().endswith("idle")]
        return min(found, key=len) if found else None

    def glow(self, material):
        """What the material shows by its own light, as a key into self.textures, or None.

        That is its glow picture (black where nothing glows), tinted by the material's glow colour.
        """
        if material in self.glows:
            return self.glows[material]
        chalk = self.chalk(material)
        if chalk:
            self.glows[material] = chalk
            return chalk
        if material.rsplit("/", 1)[-1] in GLOW_DOES_NOT_FIT:
            self.glows[material] = None
            return None
        picture, colour = None, None
        for path, pkg, props in self.chain(material):
            for value in props.get("VectorParameterValues") or []:
                name = (value.get("ParameterInfo") or {}).get("Name", "")
                if colour is None and GLOW_COLOUR.search(name) and value.get("ParameterValue"):
                    colour = value["ParameterValue"][:3]
            for i, item in enumerate(pkg.imports):
                if picture is None and item["class"] == "Texture2D" and GLOW_PICTURE.search(item["name"]):
                    picture = pkg.package_of(-(i + 1))
        key = None
        if picture:
            key = picture if colour is None else picture + "|" + ",".join(f"{c:.3f}" for c in colour)
            if key not in self.textures:
                found = self.package(picture) and texture_pixels(self.package(picture))
                if not found:
                    key = None
                else:
                    width, height, pixels = found
                    if colour is not None:
                        for c in range(3):
                            pixels[c::4] = bytes(min(255, int(v * colour[c])) for v in pixels[c::4])
                    pixels[3::4] = b"\xff" * (width * height)
                    self.textures[key] = png(width, height, pixels)
        self.glows[material] = key
        return key

    def effect_kind(self, material, mesh_name):
        """Which of the viewer's own soft shadings stands in for an effect mesh, or None to leave it out.

        The game's effect materials cannot be copied, so only the ones with a clear shape are imitated.
        """
        name = f"{material.rsplit('/', 1)[-1]} {mesh_name}".lower()
        if "shadow" in name:
            return "shadow"
        if "shaft" in name or "windowray" in name or "godray" in name:
            return "shaft"
        if "portalray" in name:
            return "portal"
        return None

    def load_mesh(self, path):
        if path not in self.meshes:
            pkg = self.package(path)
            self.meshes[path] = mesh(pkg) if pkg else None
        return self.meshes[path]

    def find(self, name):
        """The /Game/ path of the asset file with this name, or None."""
        if self.files is None:
            self.index()
        return self.files.get(name.lower())

    def skin(self, path):
        """Skeleton and vertex weights of a skeletal mesh, or None."""
        if path not in self.skins:
            found, pkg, shape = None, self.package(path), self.load_mesh(path)
            if pkg and shape:
                bones = anim.skeleton(pkg)
                count = len(shape["positions"]) // 3
                parts = bones and anim.sections(pkg, len(shape["indices"]), count, len(bones))
                weights = parts and anim.weights(pkg, count, parts)
                if weights:
                    found = {"bones": bones, "vertex_bones": weights[0], "weights": weights[1]}
            self.skins[path] = found
        return self.skins[path]

    def sequence(self, path):
        """An animation and the skeleton it was made for, or None."""
        if path not in self.sequences:
            found, pkg = None, self.package(path)
            try:
                data = pkg and anim.sequence(pkg)
            except ValueError:                       # packed some other way: the model keeps its rest pose
                data = None
            if data:
                skeleton = pkg.props(next(e for e in pkg.exports
                                          if pkg.ref_name(e["class"]) == "AnimSequence")).get("Skeleton")
                made_for = skeleton and self.package(pkg.package_of(skeleton))
                bones = made_for and anim.skeleton(made_for)
                if bones:
                    found = (data, bones)
            self.sequences[path] = found
        return self.sequences[path]

    def animation(self, mesh_path, anim_path):
        """Every bone's matrix for every moment, as a key into self.animations, or None if nothing moves."""
        key = f"{mesh_path}|{anim_path}"
        if key not in self.animations:
            skin, found = self.skin(mesh_path), self.sequence(anim_path)
            moving = False
            if skin and found:
                data, bones = found
                count = min(300, max(2, round(data["length"] * ANIMATION_FPS) + 1))
                frames = anim.poses(skin["bones"], bones, data, count)
                moving = any(abs(a - b) > 0.01 for frame in frames for m, first in zip(frame, frames[0])
                             for a, b in zip(m, first))
            self.animations[key] = {"frames": count, "bones": len(skin["bones"]), "length": data["length"],
                                    "matrices": [v for frame in frames for m in frame for v in m]} if moving else None
        return key if self.animations[key] else None

    def pose(self, path, anim_path, positions):
        """The mesh's vertices as the animation's first moment holds them."""
        skin, found = self.skin(path), anim_path and self.sequence(anim_path)
        if not (skin and found):
            return positions
        frame = anim.poses(skin["bones"], found[1], found[0], 1)[0]
        out = []
        for v in range(len(positions) // 3):
            x, y, z = positions[v * 3:v * 3 + 3]
            px = py = pz = total = 0.0
            for k in range(4):
                weight = skin["weights"][v * 4 + k]
                if weight:
                    m = frame[skin["vertex_bones"][v * 4 + k]]
                    px += weight * (m[0] * x + m[1] * y + m[2] * z + m[3])
                    py += weight * (m[4] * x + m[5] * y + m[6] * z + m[7])
                    pz += weight * (m[8] * x + m[9] * y + m[10] * z + m[11])
                    total += weight
            out.extend((px / total, py / total, pz / total) if total else (x, y, z))
        return out

    def particles(self, path, listed=None):
        """Key into self.systems for one particle system as a map sets it up, or None if nothing is drawn."""
        import particles                              # it imports this module, so not at the top
        given = particles.parameters(listed)
        key = f"{path}|{sorted(given.items())}" if given else path
        if key not in self.systems:
            self.systems[key] = particles.emitters(self, path, given)
        return key if self.systems[key] else None

    def transforms(self, values):
        """The transforms from a component's own space out to the map's, nearest first."""
        chain, current = [], values
        while len(chain) < 8:
            chain.append((current.get("RelativeLocation", (0, 0, 0)), current.get("RelativeRotation", (0, 0, 0)),
                          current.get("RelativeScale3D", (1, 1, 1))))
            parent = current.get("AttachParent")
            if not parent or parent[1] <= 0:
                break
            current = self.merged(parent[0], parent[0].exports[parent[1] - 1])
        return chain

    def folder_idle(self, mesh_path):
        """The idle animation kept beside a mesh, for a creature whose blueprint doesn't name one."""
        folder = self.content / mesh_path.removeprefix("/Game/").rsplit("/", 1)[0]
        found = [f for place in (folder / "Animations", folder) if place.is_dir()
                 for f in place.glob("*.uasset") if f.stem.lower().endswith("idle")]
        if not found:
            return None
        own = mesh_path.rsplit("/", 1)[1][3:].lower().replace("_", "")           # without the "SK_"
        best = min(found, key=lambda f: (not f.stem.lower().replace("_", "").startswith(own), len(f.stem), f.stem))
        return "/Game/" + best.relative_to(self.content).with_suffix("").as_posix()

    def scene(self, piece, group="", world=None, numbers=None, hidden=False, stand=False):
        """Everything with a model in <piece>.umap, as triangles in block units relative to the piece.

        Given a package and the numbers of some of its exports, only those are read (a blueprint's parts).
        A map's own parts are kept for the next time, so they are not to be changed.
        """
        if world is not None:
            return self._scene(piece, world, numbers, hidden, stand)
        if (piece, group) not in self.scenes:
            file = self.map_for(piece, group)
            out = self._scene(piece, Package(file), None, hidden, stand) if file else []
            for part in out:                              # a list of numbers takes four times the room of an array
                part.update({name: array(kind, part[name]) for name, kind in (("positions", "d"), ("uvs", "d"),
                                                                              ("indices", "I")) if name in part})
            self.scenes[piece, group] = out
            self.scene_numbers += size_of(out)
            while self.scene_numbers > SCENES_KEPT and len(self.scenes) > 1:
                self.scene_numbers -= size_of(self.scenes.popitem(last=False)[1])
        self.scenes.move_to_end((piece, group))
        return self.scenes[piece, group]

    def _scene(self, piece, world, numbers, hidden, stand):
        out = []
        for number, export in enumerate(world.exports, 1):
            if numbers is not None and number not in numbers:
                continue
            kind = world.ref_name(export["class"])
            lamp = kind in ("PointLightComponent", "SpotLightComponent")
            if not lamp and kind not in ("StaticMeshComponent", "SkeletalMeshComponent", "ParticleSystemComponent",
                                         *INSTANCED):
                continue
            had, placements = len(out), []
            try:
                values = self.merged(world, export)
                particles = kind == "ParticleSystemComponent"
                path = "" if lamp else values.get("system" if particles else "mesh")
                if (values.get("bHiddenInGame") or values.get("bVisible") is False) and not (
                        hidden and kind == "SkeletalMeshComponent"):
                    continue
                water = path == ENGINE_PLANE and any(m and m.endswith("/M_WaterPlane_Master")
                                                     for m in values.get("OverrideMaterials", []))
                if not lamp and not water and (not path or not path.startswith("/Game/")):
                    continue
                # trap effects and anything switched off only play when the game sets them off
                if particles and ("/Traps/" in path or values.get("bAutoActivate") is False
                                  and path.rsplit("/", 1)[-1] not in SHOWN_THOUGH_OFF):
                    continue
                system = particles and self.particles(path, values.get("InstanceParameters"))
                if particles and not system:
                    continue
                shape = None if particles or lamp else WATER_SQUARE if water else self.load_mesh(path)
                if not (particles or lamp or shape):
                    continue
                chain = self.transforms(values)
                def placed(point):
                    return in_blocks(chain, point)

                def carried():                        # the whole chain as three rows of a matrix
                    origin = placed((0, 0, 0))
                    axes = [placed(tuple(1 if i == k else 0 for i in range(3))) for k in range(3)]
                    return [v for r in range(3) for v in (*(axes[k][r] - origin[r] for k in range(3)), origin[r])]

                if lamp:
                    import lighting                    # it imports this module, so not at the top
                    at, ahead = placed((0, 0, 0)), placed((1, 0, 0))
                    way = [b - a for a, b in zip(at, ahead)]
                    length = math.hypot(*way) or 1.0
                    out.append({"name": export["name"], "effect": "light", "positions": [],
                                "light": lighting.point(values, kind == "SpotLightComponent", list(at),
                                                        [v / length for v in way])})
                    continue
                if particles:
                    out.append({"name": path.rsplit("/", 1)[1], "effect": "particles", "system": system,
                                "place": carried(), "texture": None, "glow": None, "frames": 1, "motion": None,
                                "positions": [], "uvs": [], "indices": []})
                    continue
                flat, motion = shape["positions"], None
                if world.ref_name(export["class"]) == "SkeletalMeshComponent" and self.skin(path):
                    name = path.rsplit("/", 1)[1]
                    idle = values.get("anim")
                    if not idle and name not in OPENING:           # some creatures' blueprints start it instead
                        idle = self.blueprint_idle(world, export)
                    if not idle and stand:
                        idle = self.folder_idle(path)
                    if idle and "hidden" in idle.lower():          # a chest the game has not revealed yet
                        idle = None
                    opening = name in OPENING and self.find(OPENING[name])
                    moves = self.animation(path, opening or idle) if opening or idle else None
                    if moves:
                        motion = {"animation": moves, "once": bool(opening) or waits(name, (idle or "").rsplit("/", 1)[-1]), "positions": list(flat),
                                  "bones": self.skin(path)["vertex_bones"], "weights": self.skin(path)["weights"],
                                  "place": carried()}
                    flat = self.pose(path, opening or idle, flat)
                if kind in INSTANCED:
                    model = list(zip(flat[0::3], flat[1::3], flat[2::3]))
                    copies = placements = instances(world, export)
                    positions = all_in_blocks(chain, [copied(point, m) for m in copies for point in model])
                else:
                    copies = [None]
                    positions = all_in_blocks(chain, zip(flat[0::3], flat[1::3], flat[2::3]))
                if not copies:
                    continue
                count = len(shape["positions"]) // 3
                every_uv = shape["uvs"] * len(copies)
                def every_copy(indices):
                    return [i + k * count for k in range(len(copies)) for i in indices]
                overrides = values.get("OverrideMaterials", [])
                for material, first, length in shape["sections"]:
                    used = overrides[material] if material < len(overrides) and overrides[material] else (
                        shape["materials"][material] if material < len(shape["materials"]) else None)
                    if not used or used.startswith("/Engine/"):  # no material, or Unreal's placeholder: not something you see
                        continue
                    if self.is_effect(used, path.rsplit("/", 1)[1]):
                        kind = self.effect_kind(used, path.rsplit("/", 1)[1])
                        if kind:
                            indices = every_copy(shape["indices"][first:first + length])
                            coords = every_uv
                            if kind != "shadow":          # second number: how high up, 0 at the bottom
                                heights = positions[1::3]
                                low, high = min(heights), max(heights)
                                coords = [v for i, h in enumerate(heights)
                                          for v in (every_uv[i * 2], (h - low) / (high - low or 1))]
                            out.append({"name": path.rsplit("/", 1)[1], "effect": kind, "texture": None, "glow": None,
                                        "frames": 1, "motion": None, "positions": positions, "uvs": coords,
                                        "indices": indices})
                        continue
                    paint = self.painted(used)
                    key = paint or self.colour_texture(used)
                    indices, uvs = shape["indices"][first:first + length], every_uv
                    # measured on the model as made: stretching it in a map must not change the frame size
                    frames = self.strip_frames(key, shape["positions"], shape["uvs"], indices) if key else 1
                    if key and not paint and not self.cuts_out(used):
                        key = self.without_holes(key)
                    if frames > 1:                        # show the first frame only
                        uvs = [v / frames if i & 1 else v for i, v in enumerate(uvs)]
                    flow, drawn, order = 0, positions, every_copy(indices)
                    if used.endswith("/M_Masked_Chain"):  # links repeat along a stretched chain, not stretch
                        stretch = math.prod(abs(scale[1]) for _, _, scale in chain)
                        uvs = [v * stretch if i & 1 else v for i, v in enumerate(uvs)]
                    master = self.parent_of(used)[0]
                    if master and master.endswith("/M_WaterPlane_Master"):
                        # each face gets corners of its own, or neighbours would pull each other's flow about
                        drawn = [positions[i * 3 + k] for i in order for k in range(3)]
                        uvs = [0.0] * (len(order) * 2)
                        order = list(range(len(order)))
                        uvs, flow = flow_uvs(drawn, uvs, order), FALL_SPEED
                    out.append({"name": path.rsplit("/", 1)[1], "texture": key, "frames": frames,
                                "glow": self.glow(used), "shine": self.shine(used), "flow": flow, "motion": motion, "effect": None,
                                "positions": drawn, "uvs": uvs, "indices": order})
            except Exception as error:                    # one unreadable object must not hide the rest
                self.problems.append(f"{piece}: {export['name']}: {error}")
            finally:
                if len(out) > had:                        # which placed object it belongs to
                    owner = carrier(world, export["outer"]) if numbers is None else 0
                    import placed                          # which chest it is, if it is one
                    chest = owner > 0 and placed.chest_name(world.ref_name(world.exports[owner - 1]["class"]))
                    for part in out[had:]:
                        part["actor"] = owner
                        if chest:
                            part["chest"] = chest
                    # a level's loose scenery is one actor placing many things: keep them apart
                    if numbers is None and placements and world.ref_name(world.exports[export["outer"] - 1]["class"]) == "InstancedMeshesActor":
                        out[had:] = [one for part in out[had:] for one in split_copies(part, placements, number)]
        return out
