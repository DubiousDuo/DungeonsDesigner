"""Reading Minecraft's own files: saved worlds (Java Edition) and the building files made with structure blocks,
WorldEdit, Litematica and Schematica. Nothing here ever writes to them.

What comes out is a list of boxes of blocks. A box has a corner, a size, one number per block (running along x, then
z, then up) and the list of blocks those numbers stand for: ("oak_stairs", {"facing": "east"}), or for the files of
Minecraft 1.12 and older the pair of numbers they used, (53, 0).
"""
import gzip
import json
import os
import struct
import sys
import zlib
from array import array
from collections import namedtuple
from pathlib import Path

AIR = {"air", "cave_air", "void_air", "structure_void"}
WHERE = {"overworld": ("dimensions/minecraft/overworld/region", "region"),       # the newest layout first
         "nether": ("dimensions/minecraft/the_nether/region", "DIM-1/region"),
         "end": ("dimensions/minecraft/the_end/region", "DIM1/region")}
FILES = (".nbt", ".schem", ".schematic", ".litematic")
SPANNING = 2529                         # before this data version a block's number could run on into the next long
MOST = 512 * 512 * 400                  # a building file of more blocks than this is refused

Box = namedtuple("Box", "x y z w h d index states")


# ---- the file format -------------------------------------------------------
class _Reader:
    def __init__(self, data):
        self.data, self.at = data, 0

    def take(self, form, size):
        value = struct.unpack_from(form, self.data, self.at)[0]
        self.at += size
        return value

    def bytes(self, length):
        if length < 0 or self.at + length > len(self.data):
            raise ValueError("this file is incomplete")
        value = self.data[self.at:self.at + length]
        self.at += length
        return value

    def text(self):
        return bytes(self.bytes(self.take(">H", 2))).decode("utf-8", "replace")

    def value(self, kind):
        if kind == 10:
            out = {}
            while inner := self.take(">B", 1):
                name = self.text()
                out[name] = self.value(inner)
            return out
        if kind == 9:
            inner, count = self.take(">B", 1), self.take(">i", 4)
            return [self.value(inner) for _ in range(count)] if inner and count > 0 else []
        if kind == 8:
            return self.text()
        if kind in (7, 11, 12):                                   # lists of numbers stay as bytes, as they lie
            return self.bytes(self.take(">i", 4) * {7: 1, 11: 4, 12: 8}[kind])
        form, size = {1: (">b", 1), 2: (">h", 2), 3: (">i", 4), 4: (">q", 8), 5: (">f", 4), 6: (">d", 8)}[kind]
        return self.take(form, size)


def nbt(data):
    """The contents of an NBT file, packed or not."""
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    elif data[:1] == b"\x78":
        data = zlib.decompress(data)
    reader = _Reader(data)
    try:
        if reader.take(">B", 1) != 10:
            raise ValueError("this isn't a Minecraft (Java Edition) file")
        reader.text()
        return reader.value(10)
    except (struct.error, KeyError, IndexError, RecursionError):
        raise ValueError("this file is damaged or isn't from Minecraft (Java Edition)")


def _ints(raw):
    return list(struct.unpack(f">{len(raw) // 4}i", raw))


LOW, HIGH = bytes(v & 15 for v in range(256)), bytes(v >> 4 for v in range(256))


def _halves(raw):
    """Half-bytes as one byte each; the first of a pair is the low half."""
    out = bytearray(len(raw) * 2)
    out[0::2], out[1::2] = raw.translate(LOW), raw.translate(HIGH)
    return bytes(out)


def _numbers(raw, count, bits, spanning):
    """The block numbers packed into longs, `bits` each."""
    longs = array("Q", bytes(raw))
    if bits in (4, 8):                                            # these never run on: read them straight off
        longs.byteswap()
        flat = longs.tobytes()
        return (_halves(flat) if bits == 4 else flat)[:count]
    if sys.byteorder == "little":
        longs.byteswap()
    mask, kind = (1 << bits) - 1, "B" if bits <= 8 else "H"
    if not spanning:
        each = 64 // bits
        out = array(kind, bytes(len(longs) * each * (1 if kind == "B" else 2)))
        for j in range(each):
            shift = j * bits
            out[j::each] = array(kind, [v >> shift & mask for v in longs])
    else:                                                         # the pattern comes round every `bits` longs
        longs.extend([0] * (-len(longs) % bits))
        out = array(kind, bytes(len(longs) // bits * 64 * (1 if kind == "B" else 2)))
        for j in range(64):
            first, shift = divmod(j * bits, 64)
            if shift + bits <= 64:
                part = [v >> shift & mask for v in longs[first::bits]]
            else:
                rest = 64 - shift
                part = [(v >> shift | w << rest) & mask for v, w in zip(longs[first::bits], longs[first + 1::bits])]
            out[j::64] = array(kind, part)
    out = out[:count]
    return out.tobytes() if kind == "B" else out


def _state(entry):
    """A block of a list of blocks: {"Name", "Properties"}, or since 26.4 just its name or {"id", "properties"}."""
    if isinstance(entry, dict) and set(entry) == {""}:            # how a list of mixed kinds wraps its entries
        entry = entry[""]
    if isinstance(entry, str):
        return entry.removeprefix("minecraft:"), {}
    name = entry.get("Name") or entry.get("id") or "air"
    return name.removeprefix("minecraft:"), entry.get("Properties") or entry.get("properties") or {}


def _written(text):
    """A block written out as WorldEdit does: minecraft:oak_stairs[facing=east,half=bottom]"""
    name, _, rest = text.partition("[")
    return name.removeprefix("minecraft:"), dict(p.split("=", 1) for p in rest.rstrip("]").split(",") if "=" in p)


def _local(pairs):
    """Values as the numbers of a list of the different ones."""
    states = list(dict.fromkeys(pairs))
    lookup = {pair: i for i, pair in enumerate(states)}
    numbers = map(lookup.__getitem__, pairs)
    return (bytes(numbers) if len(states) <= 256 else array("H", numbers)), states


def is_air(state):
    return state[0] in AIR or state[0] == 0


# ---- worlds ----------------------------------------------------------------
def saves():
    """The folders on this computer that the usual launchers keep worlds in."""
    roaming, home = Path(os.environ.get("APPDATA") or Path.home()), Path.home()
    found = [roaming / ".minecraft" / "saves"]
    for top, inner in ((roaming / "ModrinthApp" / "profiles", ("saves",)),
                       (roaming / "PrismLauncher" / "instances", ("minecraft/saves", ".minecraft/saves")),
                       (home / "curseforge" / "minecraft" / "Instances", ("saves",))):
        if top.is_dir():
            found += [one / part for one in sorted(top.iterdir()) for part in inner]
    return [folder for folder in found if folder.is_dir()]


def _owner(folder):
    """Which launcher profile a saves folder belongs to, for telling worlds of one name apart."""
    parts = folder.parts
    for top in ("profiles", "instances", "Instances"):
        if top in parts:
            return parts[parts.index(top) + 1]
    return "Minecraft"


def region_folder(world, dimension="overworld"):
    return next((world / part for part in WHERE[dimension] if any((world / part).glob("r.*.mca"))), None)


def _player(world, data):
    """Where the player last stood: (x, y, z, dimension), or None."""
    def spot(tag):
        pos, place = tag.get("Pos") or [], str(tag.get("Dimension", "overworld"))
        if len(pos) != 3:
            return None
        return (*(int(v // 1) for v in pos), {"-1": "nether", "1": "end", "0": "overworld"}.get(
            place, next((d for d in ("nether", "end") if d in place), "overworld")))
    if spot(data.get("Player") or {}):
        return spot(data["Player"])
    kept = [f for part in ("players/data", "playerdata") for f in (world / part).glob("*.dat")]
    for file in sorted(kept, key=lambda f: -f.stat().st_mtime):
        try:
            if found := spot(nbt(file.read_bytes())):
                return found
        except (OSError, ValueError, EOFError, zlib.error):
            continue
    return None


def kit_areas(world):
    """The areas an old ModKit world lists for its converter: {"name", "from": [x, y, z], "to": [x, y, z]}."""
    try:
        listed = json.loads((world / "objectgroup.json").read_text(encoding="utf-8-sig"))["objects"]
        found = []
        for one in listed:
            a, b = one["pos"], one.get("pos2") or [p + s - 1 for p, s in zip(one["pos"], one["size"])]
            found.append({"name": str(one.get("id", "area")), "from": [min(p) for p in zip(a, b)],
                          "to": [max(p) for p in zip(a, b)]})
        return found
    except (OSError, ValueError, KeyError, TypeError):
        return []


def world_info(world):
    """What a world folder holds, or None if it isn't one."""
    try:
        data = nbt((world / "level.dat").read_bytes())
        data = data.get("Data", data)
    except (OSError, ValueError, EOFError, zlib.error):
        return None
    spawn = data.get("spawn")
    if isinstance(spawn, dict) and isinstance(spawn.get("pos"), (bytes, bytearray)):
        spawn = _ints(spawn["pos"])
    else:
        spawn = [data.get("SpawnX", 0), data.get("SpawnY", 64), data.get("SpawnZ", 0)]
    version = (data.get("Version") or {}).get("Name") or "1.8 or older"
    problem = None
    if (world / "region3d").is_dir():
        problem = "it was made with the Cubic Chunks mod, whose files this can't read"
    elif not any(region_folder(world, d) for d in WHERE):
        problem = "it has no saved land"
    return {"name": str(data.get("LevelName") or world.name), "folder": str(world), "owner": _owner(world.parent),
            "version": str(version), "spawn": spawn, "player": _player(world, data), "areas": kit_areas(world),
            "problem": problem, "played": (world / "level.dat").stat().st_mtime,
            "places": [d for d in WHERE if region_folder(world, d)]}


def worlds():
    """Every world found on this computer, last played first."""
    found = [info for folder in saves() for world in folder.iterdir()
             if (world / "level.dat").is_file() and (info := world_info(world))]
    return sorted(found, key=lambda info: -info["played"])


class Region:
    """One of a world's region files: up to 32 by 32 chunks."""

    def __init__(self, path):
        self.path, self.file = path, open(path, "rb")
        self.table = self.file.read(4096)

    def chunk(self, cx, cz):
        at = 4 * ((cx & 31) + (cz & 31) * 32)
        where = int.from_bytes(self.table[at:at + 3], "big")
        if not where:
            return None
        self.file.seek(where * 4096)
        length, how = struct.unpack(">IB", self.file.read(5))
        if how & 128:                                             # too big for the region file: it has one of its own
            raw = (self.path.parent / f"c.{cx}.{cz}.mcc").read_bytes()
        else:
            raw = self.file.read(length - 1)
        how &= 127
        if how == 4:
            raise ValueError("this world uses LZ4 compression, which can't be read. Save the area as a schematic instead, or "
                             "set region-file-compression to deflate")
        return nbt(raw if how == 3 else gzip.decompress(raw) if how == 1 else zlib.decompress(raw))


def _sections(chunk):
    """A chunk's 16 by 16 by 16 pieces that aren't all air: (height, numbers, blocks)."""
    version, chunk = chunk.get("DataVersion", 0), chunk.get("Level", chunk)
    for part in chunk.get("sections") or chunk.get("Sections") or []:
        level = part.get("Y", 0)
        if "Blocks" in part:                                      # 1.12 and older
            blocks, data = bytes(part["Blocks"]), _halves(bytes(part.get("Data") or bytes(2048)))
            if part.get("Add"):
                blocks = [low | high << 8 for low, high in zip(blocks, _halves(bytes(part["Add"])))]
            pairs = list(zip(blocks, data))
            if part.get("Palette"):                               # with the JEID mod they are places in a list instead
                listed = _ints(part["Palette"])
                pairs = [divmod(listed[block << 4 | value], 16) for block, value in pairs]
            index, states = _local(pairs)
        else:
            held = part.get("block_states") or {"palette": part.get("Palette"), "data": part.get("BlockStates")}
            if not held.get("palette"):
                continue
            states = [_state(entry) for entry in held["palette"]]
            if held.get("data") and len(states) > 1:
                bits = max(4, (len(states) - 1).bit_length())
                index = _numbers(held["data"], 4096, bits, version < SPANNING)
            else:
                index, states = bytes(4096), states[:1]
        if not all(is_air(state) for state in states):
            yield level, index, states


def _marks(chunk):
    """The structure blocks in a chunk. Worlds for the old ModKit mark their doors and regions with them:
    {"name", "about": what was typed into it, "pos", "size"}."""
    chunk = chunk.get("Level", chunk)
    for one in chunk.get("block_entities") or chunk.get("TileEntities") or []:
        if "structure" in str(one.get("id", "")).lower() and one.get("name"):
            yield {"name": str(one["name"]).removeprefix("minecraft:"), "about": str(one.get("metadata") or ""),
                   "pos": [one.get(axis, 0) + one.get(f"pos{axis.upper()}", 0) for axis in "xyz"],
                   "size": [one.get(f"size{axis}", 0) for axis in "XYZ"]}


def read_world(world, first, last, dimension="overworld"):
    """The blocks of a world between two corners (x, z), whole chunks at a time, how many chunks are missing, and the
    structure blocks there."""
    folder = region_folder(world, dimension)
    if not folder:
        raise ValueError("there is no saved land in that area")
    files, boxes, missing, marks = {}, [], 0, []
    try:
        for cz in range(first[1] >> 4, (last[1] >> 4) + 1):
            for cx in range(first[0] >> 4, (last[0] >> 4) + 1):
                key = cx >> 5, cz >> 5
                if key not in files:
                    path = folder / f"r.{key[0]}.{key[1]}.mca"
                    files[key] = Region(path) if path.is_file() and path.stat().st_size >= 8192 else None
                chunk = files[key].chunk(cx, cz) if files[key] else None
                if not chunk:
                    missing += 1
                    continue
                boxes += [Box(cx * 16, level * 16, cz * 16, 16, 16, 16, index, states)
                          for level, index, states in _sections(chunk)]
                marks += _marks(chunk)
    except (OSError, EOFError, zlib.error, struct.error) as error:
        raise ValueError(f"part of this world can't be read ({error})")
    finally:
        for one in files.values():
            if one:
                one.file.close()
    return boxes, missing, marks


# ---- building files --------------------------------------------------------
def _varints(raw):
    out, value, shift = [], 0, 0
    for byte in raw:
        value |= (byte & 127) << shift
        if byte & 128:
            shift += 7
        else:
            out.append(value)
            value = shift = 0
    return out


def _checked(w, h, d):
    if min(w, h, d) < 1 or w * h * d > MOST:
        raise ValueError(f"a building of {w} by {h} by {d} blocks can't be read")
    return w * h * d


def _flat(index, states):
    if index and max(index) >= len(states):
        raise ValueError("this file uses blocks it doesn't list")
    return bytes(index) if len(states) <= 256 else array("H", index)


def read_file(name, data):
    """The blocks of a building file."""
    kind = Path(name).suffix.lower()
    if kind not in FILES:
        raise ValueError(f"choose a {', '.join(FILES)} file")
    try:
        root = nbt(data)
        root = root.get("Schematic", root)
        if "Regions" in root:                                     # Litematica
            boxes = []
            for part in root["Regions"].values():
                size, corner = ([part[key][axis] for axis in "xyz"] for key in ("Size", "Position"))
                corner = [at + min(0, length + 1) for at, length in zip(corner, size)]      # sizes can run backwards
                w, h, d = (abs(v) for v in size)
                count, states = _checked(w, h, d), [_state(entry) for entry in part["BlockStatePalette"]]
                numbers = _numbers(part["BlockStates"], count, max(2, (len(states) - 1).bit_length()), True)
                boxes.append(Box(*corner, w, h, d, _flat(numbers, states), states))
            return boxes
        if "size" in root and "blocks" in root:                   # structure blocks
            w, h, d = root["size"]
            count, palette = _checked(w, h, d), root.get("palette") or root["palettes"][0]
            states = [_state(entry) for entry in palette] + [("air", {})]
            index = [len(states) - 1] * count                     # places it doesn't list are left as they are
            for block in root["blocks"]:
                x, y, z = block["pos"]
                index[(y * d + z) * w + x] = block["state"]
            return [Box(0, 0, 0, w, h, d, _flat(index, states), states)]
        w, h, d = (root[key] & 0xFFFF for key in ("Width", "Height", "Length"))
        count, held = _checked(w, h, d), root.get("Blocks")
        if "Palette" in root or isinstance(held, dict):           # WorldEdit since 1.13
            palette, numbers = (held["Palette"], held["Data"]) if isinstance(held, dict) else (root["Palette"], root["BlockData"])
            states = [("air", {})] * (max(palette.values()) + 1)
            for text, number in palette.items():
                states[number] = _written(text)
            index = _varints(bytes(numbers))
        else:                                                     # the old numbered kind
            blocks = bytes(held)
            if root.get("AddBlocks"):                             # here the first of a pair is the high half
                more = _halves(bytes(root["AddBlocks"]))
                more = bytes(v for pair in zip(more[1::2], more[0::2]) for v in pair)
                blocks = [low | high << 8 for low, high in zip(blocks, more + bytes(count))]
            index, states = _local([(block, value & 15) for block, value in zip(blocks, bytes(root["Data"]))])
        if len(index) != count:
            raise ValueError("this file is damaged: its block count is wrong")
        return [Box(0, 0, 0, w, h, d, _flat(index, states), states)]
    except (KeyError, TypeError, IndexError, EOFError, zlib.error, struct.error, OSError):
        raise ValueError("this file is damaged or not supported")


if __name__ == "__main__":
    # numbers packed both ways come back as they went in
    import random
    for bits in (2, 4, 5, 6, 8, 9, 11):
        want = [random.randrange(1 << bits) for _ in range(4096)]
        whole = sum(v << i * bits for i, v in enumerate(want)).to_bytes(-(-4096 * bits // 64) * 8, "little")
        packed = b"".join(whole[i:i + 8][::-1] for i in range(0, len(whole), 8))
        assert list(_numbers(packed, 4096, bits, True)) == want, bits
        each = 64 // bits
        packed = b"".join(sum(v << j * bits for j, v in enumerate(want[i:i + each])).to_bytes(8, "big")
                          for i in range(0, 4096, each))
        assert list(_numbers(packed, 4096, bits, False)) == want, bits
    print("ok")
