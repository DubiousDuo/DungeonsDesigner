"""Can players get to what opens each gate? Walks a map of the user's own as it will be built, with its gates shut."""
import re
import struct
from array import array

import edits
import mcmap
import myregions

NAMES = {"fight": "Fight", "ambush": "Ambush", "lever": "Lever or button", "beacon": "Beacon", "key": "Key",
         "lock": "Locked gate", "finish": "End point", "exitgate": "Exit gate"}
GATE_TALL = 4                           # a gate stops people at least this high
FLAT = re.compile(r"pressure_plate|redstone_wire|repeater|comparator|trapdoor|waterlily|tripwire")      # lie on the floor


def _blocks(tile, name_of, flat):
    """The tile's blocks, one byte each: 1 for one that is in the way. flat: whether things that lie on the floor are."""
    width, height, depth = tile["size"]
    n, raw = width * height * depth, edits.unpack(tile["blocks"])
    blocks = lambda number: bool(number) and not edits.SOFT.search(name_of(number) or "") \
        and not mcmap.OPENS.search(name_of(number) or "") and (flat or not FLAT.search(name_of(number) or ""))
    if len(raw) <= 2 * n:
        return bytes(raw[:n]).translate(bytes(map(blocks, range(256))))
    ids = array("H", bytes(raw[:2 * n]))
    ids.byteswap()
    kinds = {number: blocks(number) for number in set(ids)}
    return bytes(map(kinds.__getitem__, ids))


class Map:
    def __init__(self, tile, name_of, flat=True):
        self.width, self.height, self.depth = tile["size"]
        self.area = self.width * self.depth
        self.ground = _blocks(tile, name_of, flat)
        self.stops = bytearray(self.ground)
        walls = edits.unpack(tile["boundaries"]) if tile.get("boundaries") else b""
        for x, y, z, tall in struct.iter_unpack(">4H", walls[:len(walls) // 8 * 8]):
            self.fill(self.stops, x, y, z, tall)

    def fill(self, stops, x, y, z, tall):
        if x < self.width and z < self.depth:
            for up in range(max(0, y), min(self.height, y + tall)):
                stops[(up * self.depth + z) * self.width + x] = 1

    def reached(self, start, shut):
        """Everywhere players get to with these gates shut, as one byte for each block."""
        stops = bytearray(self.stops)
        for gate in shut:
            (x, y, z), (wide, _, deep) = (myregions._opening(gate)[k] for k in ("pos", "size"))
            for a in range(x, x + wide):
                for c in range(z, z + deep):
                    self.fill(stops, a, y, c, max(GATE_TALL, gate["size"][1]))
        room, step = bytes(stops) + bytes(3 * self.area), 8 * self.area
        free = int.from_bytes(b"\1" * len(room), "little") ^ int.from_bytes(room, "little")
        can = (int.from_bytes(self.ground, "little") << step) & free & (free >> step)
        stand, seen = bytearray(can.to_bytes(len(room) + self.area, "little")[:len(room)]), bytearray(len(room))
        for cell in self.cells(start, 0):
            if stand[cell] and not seen[cell]:
                mcmap._walk(stand, room, self.width, self.depth, cell, seen)
        return seen

    def cells(self, region, round_it):
        """The blocks of a region's floor and those next to it, a step up and down included."""
        (x, y, z), (wide, _, deep) = region["pos"], region["size"]
        for up in range(max(0, y - 1), min(self.height, y + 2)):
            for c in range(max(0, z - round_it), min(self.depth, z + deep + round_it)):
                for a in range(max(0, x - round_it), min(self.width, x + wide + round_it)):
                    yield (up * self.depth + c) * self.width + a

    def at(self, seen, region):
        return any(seen[cell] for cell in self.cells(region, region["kind"] not in ("fight", "ambush")))


def notes(tile, regions, name_of):
    """One sentence if players would get stuck in front of a gate, else nothing. Things that lie on the floor count both
    as a step up and as nothing: one can shut a low doorway, or be the lid of a hole. Either way through is enough."""
    return _notes(tile, regions, name_of, True) and _notes(tile, regions, name_of, False)


def _notes(tile, regions, name_of, flat):
    """Only gates are to blame: a place that can't be walked to with every gate open is left alone (there may be a way
    this doesn't know)."""
    named = list(myregions._named(regions))
    of = lambda kind, letter: [region for region in regions if region["kind"] == kind and region.get("link") == letter]
    starts, steps = [r for r in regions if r["kind"] == "start"], myregions._steps(named)
    lasting = {}                                                    # letter -> the step that opens its gates
    for number, step in enumerate(steps):
        if step[0][0]["kind"] != "lock" and step[0][0].get("link"):
            lasting[step[0][0]["link"]] = number
    walked = [ambush for letter, ambush in myregions.walked_into(regions).items() if letter not in lasting]
    # a gate that is open until its ambush starts is no obstacle
    opened = {*lasting, *(ambush["link"] for ambush in walked)} - myregions._traps(regions)
    shut = [region for region in regions if region["kind"] == "gate" and region.get("link") in opened]
    walked = [ambush for ambush in walked if any(gate["link"] == ambush["link"] for gate in shut)]
    shut += [region for region in regions if region["kind"] in ("lock", "exitgate")]
    steps = steps + [[(region, "")] for region in myregions.endings(regions)]
    if not starts or not shut:
        return []
    ground, begin = Map(tile, name_of, flat), starts[0]

    def wanted(step):
        """What players have to get to for this objective: every region of a group, or the group's one."""
        region = step[0][0]
        if region["kind"] == "ambush":                              # it comes to the players
            return []
        keys = of("key", region.get("link")) if region["kind"] == "lock" and region.get("link") else []
        return keys + [region for region, _ in step]           # the game puts the key at any one of its places

    done, stuck = 0, None
    while shut:
        seen, before = ground.reached(begin, shut), len(shut)
        for ambush in [a for a in walked if ground.at(seen, a)]:
            shut = [gate for gate in shut if gate["kind"] != "gate" or gate["link"] != ambush["link"]]
        while done < len(steps):
            stuck = next((region for region in wanted(steps[done]) if not ground.at(seen, region)), None)
            if stuck:
                break
            region = steps[done][0][0]
            shut = [gate for gate in shut if gate is not region and not (
                gate["kind"] == "gate" and lasting.get(gate["link"]) == done)]
            done += 1
        if len(shut) == before:
            break
    if not shut:
        return []
    anywhere = ground.reached(begin, [])
    for region in ([stuck] if done < len(steps) else []) + walked:
        if ground.at(seen, region) or not ground.at(anywhere, region):
            continue
        behind = [gate for gate in shut if ground.at(ground.reached(begin, [g for g in shut if g is not gate]), region)]
        title = lambda r: (f"{regions.index(r) + 1}. {'Gate' if r['kind'] == 'gate' else NAMES[r['kind']]} "
                           f"{r.get('link') or ''}").strip()
        return [f"Players may get stuck. \"{title(region)}\" is behind "
                + (f"\"{title(behind[0])}\", which is still shut then." if behind else "gates that are still shut then.")
                + " Move one of them, or change the order of the objectives."]
    return []
