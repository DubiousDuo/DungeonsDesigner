"""A whole Minecraft world in the Designer, loaded chunk by chunk. The world itself is only ever read.

Opening one prepares it once: areas of 16 by 16 chunks are read, caves nobody can look into are closed with stone, and what
is left goes to "World cache", one small file an area. An area is prepared again only when Minecraft has written to it since.
What the user builds is kept apart, in "Projects/Worlds/<world>": one file an area with the changed blocks, by their
Minecraft coordinates. Whatever turns the world into something for the game reads the blocks here too (gather), with the
same changes on top, so it gets what the Designer shows.
"""
import collections
import hashlib
import json
import re
import struct
import threading
import time
import zlib
from array import array
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import edits
import marks
import mcblocks
import mcmap
import mcread
import ownmap

WIDE, AREA, EDGE, DEEP = 16, 16, 1, 10              # a chunk; chunks across an area; chunks read around it; see gather()
PACKS = "squidcoast", "mooncorecaverns"             # every block has to have a picture in both: the game can show it with either
LOOK = "world"                                      # what it is shown with here: a mix of the game's packs, see worldpictures.json
NOT_OFFERED = re.compile(r"leaves:([4-7]|1\d)|custom_([6-9]|1\d):.*")       # the same leaves with a solid top, and slots without a picture
AIR, STONE = 0, 1                                   # the first two codes, see Codes
FLOOR, CEILING = -64, 320
MOST = 4096                                         # blocks across
FORMAT = 1                                          # of the prepared files: another number has them all made again
WORKERS = 9
N = mcblocks.NUMBERS
FULL = {N[name] for name in """stone grass dirt cobblestone planks bedrock sand gravel gold_ore iron_ore coal_ore log sponge lapis_ore lapis_block
    sandstone wool gold_block iron_block double_stone_slab brick_block bookshelf mossy_cobblestone obsidian diamond_ore diamond_block crafting_table
    furnace redstone_ore snow clay pumpkin netherrack soul_sand glowstone lit_pumpkin stonebrick brown_mushroom_block red_mushroom_block melon_block
    mycelium nether_brick emerald_ore emerald_block redstone_block quartz_ore quartz_block double_wooden_slab stained_hardened_clay log2 hay_block
    hardened_clay coal_block packed_ice red_sandstone double_stone_slab2 podzol""".split()}     # nobody can look through these
THIN = {N[name] for name in "tallgrass deadbush yellow_flower red_flower double_plant snow_layer brown_mushroom red_mushroom sapling".split()}
SAVED = "full", "fullchunk", "postprocessed"        # how Minecraft calls a chunk that is finished
UNREADABLE = "Part of the world could not be read. If it is open in Minecraft, save and quit to the title screen, then try again."


class Codes:
    """The blocks of an area as one byte each."""
    def __init__(self, blocks):
        self.blocks, self.known, self.listed, self.states, self.lost = blocks, {(0, 0): AIR, (1, 0): STONE}, [(0, 0), (1, 0)], {}, 0

    def of(self, state):
        key = tuple(state) if isinstance(state[1], int) else (state[0], *sorted(state[1].items()))      # numbers: Minecraft 1.12 and older
        if key not in self.states:
            number, data, how = self.blocks.turn(state)
            self.states[key] = self.kind(number, data), how, f"{state[0]} -> {mcblocks.NAMES[number]}:{data}"
        return self.states[key][0]

    def kind(self, number, data):
        block = (number, data) if number else (0, 0)
        if block not in self.known:
            if len(self.listed) < 256:
                self.known[block] = len(self.listed)
                self.listed.append(block)
            else:                                               # too many kinds in one place: the same block, turned another way
                self.lost += 1
                self.known[block] = next((i for i, one in enumerate(self.listed) if one[0] == number), STONE)
        return self.known[block]

    def table(self, wanted):
        """For translate(): 1 for the blocks with these numbers."""
        return bytes(int(i < len(self.listed) and self.listed[i][0] in wanted) for i in range(256))


regions = {}


def read(folder, cx, cz):
    """A chunk's finished sections by height, or None."""
    key = cx >> 5, cz >> 5
    if key not in regions:
        path = Path(folder) / f"r.{key[0]}.{key[1]}.mca"
        regions[key] = mcread.Region(path) if path.is_file() and path.stat().st_size >= 8192 else None
    chunk = regions[key] and regions[key].chunk(cx, cz)
    if not chunk or str(chunk.get("Status", (chunk.get("Level") or {}).get("Status", "full"))).removeprefix("minecraft:") not in SAVED:
        return None
    return {level: (index, states) for level, index, states in mcread._sections(chunk)}


def cut(section, codes):
    """A section as 4096 codes."""
    if section is None:
        return bytes(4096)
    index, states = section
    table = [codes.of(state) for state in states]
    if isinstance(index, bytes):
        return index.translate(bytes(table + [0] * (256 - len(table))))
    return bytes(map(table.__getitem__, index))


# found: (column, row) with the edge -> its lowest level that was read; cells: a code a block, along x, then z, then up from "low"
Gathered = collections.namedtuple("Gathered", "codes found low side flat tall cells")


def gather(folder, first, blocks, changes=None):
    """The blocks of the area whose first chunk is "first", with EDGE chunks more around it, or None where there is no land.

    Read from the top down until nothing is open to the sky any more, and as deep as something can be seen from next
    door. Air more than DEEP blocks away from open sky becomes stone: caves end there. That is what keeps it small.
    changes: {(x, y, z): (number, data)} in Minecraft's coordinates, put in after that, so what is dug out stays open."""
    codes, across = Codes(blocks), AREA + 2 * EDGE
    found, floors, deepest = {}, {}, {}
    for z in range(across):
        for x in range(across):
            sections = read(folder, first[0] + x - EDGE, first[1] + z - EDGE)
            if sections is None:
                continue
            coded = found[x, z] = {}
            open_, level = int.from_bytes(bytes([1]) * 256, "little"), max(sections, default=FLOOR // 16 - 1)
            floors[x, z], deepest[x, z] = FLOOR, sections
            while open_ and level >= FLOOR // 16:                 # from the top down until no column is open to the sky any more
                part = coded[level] = cut(sections.get(level), codes)
                solid = part.translate(codes.table(FULL))
                for y in range(15, -1, -1):
                    open_ &= ~int.from_bytes(solid[y * 256:y * 256 + 256], "little")
                    if not open_:
                        floors[x, z] = level * 16 + y
                        break
                level -= 1
    if not found:
        return None
    for (x, z), coded in found.items():                         # and as deep as something can be seen from next door
        need = min(floors[a, b] for a in range(x - 1, x + 2) for b in range(z - 1, z + 2) if (a, b) in floors) - DEEP - 2
        level = min(coded, default=FLOOR // 16 + 1) - 1
        while level >= FLOOR // 16 and level * 16 + 15 >= need:
            coded[level] = cut(deepest[x, z].get(level), codes)
            level -= 1
    deepest.clear()
    low, high = min(min(one, default=0) for one in found.values()) * 16 - 2, max(max(one, default=0) for one in found.values()) * 16 + 18
    side = across * WIDE
    x0, z0 = (first[0] - EDGE) * WIDE, (first[1] - EDGE) * WIDE
    mine = [(x - x0, y, z - z0, block) for (x, y, z), block in (changes or {}).items()
            if 0 <= x - x0 < side and 0 <= z - z0 < side and FLOOR <= y < CEILING and ((x - x0) // WIDE, (z - z0) // WIDE) in found]
    if mine:
        low, high = min(low, min(one[1] for one in mine) - 2), max(high, max(one[1] for one in mine) + 3)
    flat, tall = side * side, high - low
    cells, nothing = bytearray([STONE]) * (flat * tall), bytes(16)      # what isn't read is solid
    for (x, z), coded in found.items():
        top = max(coded, default=low // 16)
        for y in range(max((top + 1) * 16 - low, 0), tall):
            for row in range(16):
                at = (y * side + z * 16 + row) * side + x * 16
                cells[at:at + 16] = nothing
        for level, part in coded.items():
            for y in range(16):
                base = ((level * 16 + y - low) * side + z * 16) * side + x * 16
                for row in range(16):
                    cells[base + row * side:base + row * side + 16] = part[y * 256 + row * 16:y * 256 + row * 16 + 16]

    size = len(cells)
    every, full = int.from_bytes(bytes([1]) * size, "little"), int.from_bytes(cells.translate(codes.table(FULL)), "little")
    free = every ^ full
    raw, lit, sky = free.to_bytes(size, "little"), int.from_bytes(bytes([1]) * flat, "little"), [b""] * tall
    for y in range(tall - 1, -1, -1):
        lit &= int.from_bytes(raw[y * flat:y * flat + flat], "little")
        sky[y] = lit.to_bytes(flat, "little")
    seen = int.from_bytes(b"".join(sky), "little")
    for _ in range(DEEP):
        seen |= beside(seen, side, flat, every) & free
    closed = free ^ seen                                        # caves nobody can look into
    cells = (int.from_bytes(cells, "little") & ~(closed * 255) | closed * STONE).to_bytes(size, "little")
    if mine:
        cells = bytearray(cells)
        for x, y, z, (number, data) in mine:
            cells[((y - low) * side + z) * side + x] = codes.kind(number, data)
        cells = bytes(cells)
    return Gathered(codes, {at: min(coded, default=0) for at, coded in found.items()}, low, side, flat, tall, cells)


def beside(some, side, flat, every):
    """The neighbours, on all six sides, of the blocks in "some": a number with a byte a block."""
    return (some << 8 | some >> 8 | some << 8 * side | some >> 8 * side | some << 8 * flat | some >> 8 * flat) & every


# ---- preparing, in processes of its own ------------------------------------
def begin(names):
    """Run once in each of them."""
    begin.names = names
    import ctypes
    ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), 0x4000)      # below normal: whatever else is running goes first


def prepare(job):
    """One area to its file. -> (area, its kinds of block, chunks, blocks that changed).

    The file is one line of JSON and then a code a block, all packed. The line: "kinds", the [number, data] each code
    stands for, and "chunks", [column, row, lowest layer, layers] each, in the order their blocks follow. Layers count
    from FLOOR. Under a chunk's lowest layer everything is stone, over its highest there is air.
    ".top" beside it has what is seen from above: for each of the 256 by 256 columns how high the ground is (-1: no
    land), and then its kind (number * 16 + data)."""
    folder, out, ax, az = job
    try:
        got = gather(folder, (ax * AREA, az * AREA), mcblocks.Blocks("minecraft world", begin.names, False))
    except (zlib.error, struct.error, EOFError, IndexError, KeyError) as problem:
        raise ValueError(UNREADABLE) from problem
    finally:
        for one in regions.values():                            # a file kept open would be in Minecraft's way
            if one:
                one.file.close()
        regions.clear()
    out, width = Path(out), AREA * WIDE
    heights, kinds = array("h", [-1]) * (width * width), array("H", bytes(2 * width * width))
    chunks, parts = [], []
    if got:
        codes, side, flat, low, cells = got.codes, got.side, got.flat, got.low, got.cells
        tall = min(got.tall, CEILING - low)
        edge = EDGE * WIDE
        for row in range(AREA):
            for column in range(AREA):
                if (column + EDGE, row + EDGE) not in got.found:
                    continue
                start, layers = (row * WIDE + edge) * side + column * WIDE + edge, []
                bottom = max(got.found[column + EDGE, row + EDGE] * 16 - low, 0)
                for y in range(bottom, tall):
                    at = y * flat + start
                    layers.append(b"".join([cells[at + r * side:at + r * side + WIDE] for r in range(WIDE)]))
                while layers and not any(layers[-1]):
                    layers.pop()
                solid = bytes([STONE]) * (WIDE * WIDE)
                skip = next((n for n, layer in enumerate(layers) if layer != solid), 0)
                chunks.append([column, row, bottom + skip + low - FLOOR, len(layers) - skip])
                parts += layers[skip:]
        # what is seen from above: layer by layer from the top, the columns nothing was found in yet
        shown = bytes(int(i < len(codes.listed) and i != AIR and codes.listed[i][0] not in THIN) for i in range(256))
        land = bytearray(flat)
        for column, row, *_ in chunks:
            for r in range(WIDE):
                at = (row * WIDE + edge + r) * side + column * WIDE + edge
                land[at:at + WIDE] = bytes([1]) * WIDE
        waiting = int.from_bytes(land, "little")
        for y in range(tall - 1, -1, -1):
            layer = cells[y * flat:y * flat + flat]
            fresh = int.from_bytes(layer.translate(shown), "little") & waiting
            if fresh:
                waiting ^= fresh
                there, at = fresh.to_bytes(flat, "little"), -1
                while (at := there.find(1, at + 1)) >= 0:
                    place = (at // side - edge) * width + at % side - edge
                    number, data = codes.listed[layer[at]]
                    heights[place], kinds[place] = y + low - FLOOR + 1, number * 16 + data
            if not waiting:
                break
    line = json.dumps({"kinds": got.codes.listed if got else [], "chunks": chunks}, separators=(",", ":")).encode() + b"\n"
    for ending, data in ((".area", line + b"".join(parts)), (".top", heights.tobytes() + kinds.tobytes())):
        fresh = out / f"{ax} {az}{ending}.tmp"
        fresh.write_bytes(zlib.compress(data, 5))
        edits.swap_in(fresh, out / f"{ax} {az}{ending}")
    changed = sorted({text for _, how, text in got.codes.states.values() if how in ("unknown", "out")}) if got else []
    return (ax, az), got.codes.listed if got else [], len(chunks), changed


# ---- the worlds that were opened -------------------------------------------
def key_of(folder):
    """A world's folder names the files kept for it: its own name, and a few letters for its whole path."""
    folder = Path(folder).resolve()
    plain = re.sub(r"[^a-z0-9]+", "_", folder.name.lower()).strip("_")[:40] or "world"
    return f"{plain}_{hashlib.sha256(str(folder).lower().encode()).hexdigest()[:8]}"


def changes_of(home):
    """Every changed block kept in a world's folder of "Projects/Worlds": {(x, y, z): (number, data)}."""
    out = {}
    for path in sorted(Path(home).glob("blocks *.json")):
        for place, (number, data) in json.loads(path.read_text(encoding="utf-8")).items():
            out[tuple(map(int, place.split(",")))] = number, data
    return out


def put_in(boxes, changes):
    """What mcread read, with the blocks changed here in it, so that a map made of part of a world has them too.
    changes: see changes_of."""
    boxes, at = list(boxes), {}
    for n, box in enumerate(boxes):
        at[box.x >> 4, box.y >> 4, box.z >> 4] = n
    parts = collections.defaultdict(dict)
    for (x, y, z), block in changes.items():
        parts[x >> 4, y >> 4, z >> 4][(y & 15) << 8 | (z & 15) << 4 | x & 15] = block
    for (x, y, z), blocks in parts.items():
        n = at.get((x, y, z))
        old = boxes[n] if n is not None else mcread.Box(x * 16, y * 16, z * 16, 16, 16, 16, bytes(4096), [("air", {})])
        kinds = sorted(set(blocks.values()))
        index = list(old.index)
        for cell, block in blocks.items():
            index[cell] = len(old.states) + kinds.index(block)
        states = [*old.states, *((mcmap.OURS, block) for block in kinds)]
        new = old._replace(index=mcread._flat(index, states), states=states)
        if n is None:
            boxes.append(new)
        else:
            boxes[n] = new
    return boxes


class World:
    """One world: a square of areas of it."""

    def __init__(self, folder, across, middle, home, cache):
        self.folder, self.home, self.cache = Path(folder), home, cache
        self.across = across // (AREA * WIDE)                                   # in areas
        self.first = [round(v / (AREA * WIDE) - self.across / 2) for v in middle]
        self.done, self.of, self.problem, self.ready = 0, 0, None, False
        self.about = {}                                                         # "x z" -> what its area was made from, its kinds...
        self.changes = {}                                                       # area -> {"x,y,z": [number, data]}
        self.marks = []                                                         # entrances and exits, see marks.py
        self.lock = threading.Lock()
        self.load()

    def areas(self):
        return [(self.first[0] + x, self.first[1] + z) for z in range(self.across) for x in range(self.across)]

    def made_from(self, folder, ax, az, names):
        """What an area depends on: the region files it is in, and the pictures there are."""
        corners = [(ax * AREA - EDGE, az * AREA - EDGE), ((ax + 1) * AREA, (az + 1) * AREA)]
        files = []
        for rz in range(corners[0][1] >> 5, (corners[1][1] >> 5) + 1):
            for rx in range(corners[0][0] >> 5, (corners[1][0] >> 5) + 1):
                try:
                    stat = (folder / f"r.{rx}.{rz}.mca").stat()
                    files.append([rx, rz, stat.st_mtime_ns, stat.st_size])
                except OSError:
                    pass
        return [FORMAT, names, files]

    def prepare(self, names):
        """Prepares what is new. Runs in a thread: "done", "of", "ready" and "problem" say how far it is."""
        try:
            folder = mcread.region_folder(self.folder)
            if not folder:
                raise ValueError("That world has no saved land.")
            self.cache.mkdir(parents=True, exist_ok=True)
            index = self.cache / "index.json"
            try:
                self.about = json.loads(index.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                self.about = {}
            called = hashlib.sha256(" ".join(sorted(names)).encode()).hexdigest()[:16]
            jobs, wanted = [], {}
            for ax, az in self.areas():
                made = wanted[ax, az] = self.made_from(folder, ax, az, called)
                kept = self.about.get(f"{ax} {az}")
                if not kept or kept["from"] != made or not all((self.cache / f"{ax} {az}{e}").is_file() for e in (".area", ".top")):
                    jobs.append((str(folder), str(self.cache), ax, az))
            self.of = len(jobs)
            for (ax, az), kinds, chunks, changed in self.run(jobs, names):
                self.about[f"{ax} {az}"] = {"from": wanted[ax, az], "kinds": kinds, "chunks": chunks, "changed": changed}
                self.done += 1
            if jobs:
                fresh = index.with_suffix(".tmp")
                fresh.write_text(json.dumps(self.about, separators=(",", ":")), encoding="utf-8")
                edits.swap_in(fresh, index)
            if not any(self.about[f"{ax} {az}"]["chunks"] for ax, az in self.areas()):
                raise ValueError("There is no saved land in that part of the world.")
            self.ready = True
        except Exception as problem:
            print(f"{self.folder.name}: {type(problem).__name__}: {problem}")
            self.problem = str(problem) if isinstance(problem, ValueError) else f"{type(problem).__name__}: {problem}"

    def run(self, jobs, names):
        """The areas, several at once where that can be done."""
        import os
        workers = min(WORKERS, len(jobs), max(1, (os.cpu_count() or 2) - 2))
        if workers > 1:
            left = {job[2:]: job for job in jobs}
            try:
                with ProcessPoolExecutor(workers, initializer=begin, initargs=(names,)) as pool:
                    for made in pool.map(prepare, jobs):
                        left.pop(made[0])
                        yield made
                return
            except (OSError, RuntimeError) as problem:           # none could be started, or one was ended: the rest one by one
                print(f"one at a time from here: {type(problem).__name__}: {problem}")
                jobs = list(left.values())
        begin.names = names
        for job in jobs:
            yield prepare(job)

    # ---- what the user built ----
    def load(self):
        """The changes kept from before."""
        self.home.mkdir(parents=True, exist_ok=True)
        (self.home / "about.json").write_text(json.dumps(
            {"world": str(self.folder), "blocks across": self.across * AREA * WIDE, "first area": self.first}, indent=1), encoding="utf-8")
        self.changes = {}
        for path in self.home.glob("blocks *.json"):
            ax, az = map(int, path.stem.split()[1:])
            self.changes[ax, az] = json.loads(path.read_text(encoding="utf-8"))
        self.marks = marks.load(self.home / "marks.json")

    def change(self, blocks):
        """Keeps changed blocks: [x, y, z, number, data] each, or [x, y, z] for what the world has there itself."""
        with self.lock:
            touched = set()
            for x, y, z, *block in blocks:
                if not (all(isinstance(v, int) for v in (x, y, z, *block)) and FLOOR <= y < CEILING and len(block) in (0, 2)
                        and (not block or 0 <= block[0] < 4096 and 0 <= block[1] < 16)):
                    raise ValueError("that is no block")
                area = x // (AREA * WIDE), z // (AREA * WIDE)
                here = self.changes.setdefault(area, {})
                touched.add(area)
                if block:
                    here[f"{x},{y},{z}"] = block
                else:
                    here.pop(f"{x},{y},{z}", None)
            for ax, az in touched:
                path = self.home / f"blocks {ax} {az}.json"
                fresh = path.with_suffix(".tmp")
                fresh.write_text(json.dumps(self.changes[ax, az], separators=(",", ":")), encoding="utf-8")
                edits.swap_in(fresh, path)
        return {"saved": sum(map(len, self.changes.values()))}

    def mark(self, wanted):
        """Keeps the entrances and exits: all of them each time."""
        try:
            kept = marks.clean(wanted, FLOOR, CEILING)
        except ValueError as problem:
            return {"problem": str(problem)}
        with self.lock:
            marks.save(self.home / "marks.json", kept)
            self.marks = kept
        return {"saved": len(kept)}

    # ---- what the page asks for ----
    def start(self, describe, stock, names):
        """Everything but the blocks: how big it is, the kinds of block there are, what was changed."""
        kinds = {tuple(kind) for ax, az in self.areas() for kind in self.about[f"{ax} {az}"]["kinds"]}
        kinds |= {tuple(block) for here in self.changes.values() for block in here.values()}
        changed = sorted({text for ax, az in self.areas() for text in self.about[f"{ax} {az}"]["changed"]})
        wide = self.across * AREA * WIDE
        return {"name": self.folder.name, "size": [wide, CEILING - FLOOR, wide],
                "corner": [self.first[0] * AREA * WIDE, FLOOR, self.first[1] * AREA * WIDE],
                "palette": [describe(LOOK, number, data) for number, data in sorted(kinds) if number],
                "stock": [one for one in stock if one["name"] in names and not NOT_OFFERED.fullmatch(f"{one['name']}:{one['data']}")], "pack": LOOK, "changed": changed,
                "chunks": sum(self.about[f"{ax} {az}"]["chunks"] for ax, az in self.areas()),
                "edited": {place: block for here in self.changes.values() for place, block in here.items()},
                "marks": self.marks, "missions": marks.MISSIONS}

    def area(self, ax, az):
        if (ax, az) not in self.areas():
            raise ValueError("that is outside the world")
        return (self.cache / f"{ax} {az}.area").read_bytes()

    def top(self):
        """What is seen from above, of all of it: heights and then kinds, two bytes a column, packed."""
        wide, each = self.across * AREA * WIDE, AREA * WIDE
        heights, kinds = bytearray(2 * wide * wide), bytearray(2 * wide * wide)
        for n, (ax, az) in enumerate(self.areas()):
            raw = zlib.decompress((self.cache / f"{ax} {az}.top").read_bytes())
            column, row = n % self.across * each, n // self.across * each
            for z in range(each):
                at, line = 2 * ((row + z) * wide + column), 2 * z * each
                heights[at:at + 2 * each] = raw[line:line + 2 * each]
                kinds[at:at + 2 * each] = raw[line + 2 * each * each:line + 2 * each * each + 2 * each]
        return zlib.compress(bytes(heights) + bytes(kinds), 1)


class Worlds:
    """The worlds of one Designer."""

    def __init__(self, game):
        self.game, self.open_, self.names = game, {}, None
        kept = game.project.path.parent
        self.homes, self.caches = kept / "Worlds", kept.parent / "World cache"

    def pictured(self):
        """The blocks all of PACKS have pictures for."""
        if self.names is None:
            tables = [self.game.pack_table(name)[1] for name in PACKS]
            self.names = {name for name in mcblocks.NAMES.values() if all(name in table for table in tables)}
        return self.names

    def open(self, folder, across, middle):
        info = mcread.world_info(Path(folder))
        if not info:
            return {"problem": "that isn't a Minecraft world"}
        if info["problem"]:
            return {"problem": info["problem"]}
        across = int(across)
        if across % (AREA * WIDE) or not 0 < across <= MOST:
            return {"problem": f"a world can be opened up to {MOST} blocks across"}
        key = key_of(folder)
        now = self.open_.get(key)
        if now and not now.ready and not now.problem:
            return {"key": key}                                                 # still at it
        world = self.open_[key] = World(folder, across, [float(v) for v in middle], self.homes / key, self.caches / key)
        threading.Thread(target=world.prepare, args=(self.pictured(),), daemon=True).start()
        return {"key": key}

    def changes(self, folder):
        """What was built in the world in this folder: see changes_of."""
        return changes_of(self.homes / key_of(folder))

    def progress(self, key):
        world = self.open_[key]
        return {"done": world.done, "of": world.of, "ready": world.ready, "problem": world.problem}

    def start(self, key):
        info = self.open_[key].start(self.game.describe, self.game.blocks_of(LOOK), self.pictured())
        if not info["marks"] and not self.reads_marks():
            info["missions"] = None                                             # the page leaves the tool out
        return info

    def reads_marks(self):
        """Whether the Open World mod is in the game: nothing else reads entrances and exits."""
        folder = self.game.mods and ownmap.script_folder(self.game.mods)
        return bool(folder) and (folder.parent / "OpenWorld").is_dir()


def wait(world, every=0.2):
    """For scripts: until it is prepared."""
    while not world.ready and not world.problem:
        time.sleep(every)
    return world
