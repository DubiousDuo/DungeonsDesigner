"""Looks at a map of the user's own and says where its rooms, narrow spots and ways out are. Only reads the map.
    python finders.py <map's folder, such as my_gate_test> [jump=0] [picture.png] [secrets] [pacing] [hidden]
jump: how many blocks up a player gets in one jump. 0 is the game as it is; the Movement Mod lets you jump.

Rooms: how far every spot is from the nearest wall or edge. Wide areas are rooms, what is left between them are corridors.
Narrow spots: the narrowest line everybody has to cross on the way from the start to the end (a "minimum cut"), then the same for the part
before it and the part after it. Good places for gates.
Ways out: places at the rim of the map, or over a hole, that can be reached and have nothing in the way.
Dead ends: ends that can't be seen from the main way through the map, the longest detour first. Good places for secrets.
Pacing: the way from the start past every objective to the end, and where on it the fights, the breaks and the long empty stretches are.
Hidden spots: where a block stands between a player and the game's camera, for each of the four ways the game can turn a map."""
import json
import re
import sys
from collections import Counter, deque
from pathlib import Path

import mcmap
import myregions
import reach

ROOM = 3                                # a room has a spot at least this many blocks from everything
MOST = 12                               # rooms named, the largest first
CLEARLY = 0.5                           # a narrow spot is less than half as wide as both sides of it; the mouth of a passage is up to that
WIDEST = 11                             # the widest gate worth naming; the game's own go up to 27
DEAD = 8                                # a dead end is at least this many steps long
SEES = 64                               # how far along the main way one looks for a dead end
EMPTY = 60                              # a stretch without a fight is long from here on, in blocks
BREATH = 12                             # less than this between two fights is no break
NOTICE = 6                              # mobs that stand there notice a player from about this far
# The game's camera: 45 degrees up, on a diagonal, 29 blocks away (measured for the Designer's in-game view).
SLOPE, CAMERA_UP = 0.7071, 20
SIDES = {"as it is": (-1, -1), "turned a quarter": (-1, 1), "turned half": (1, 1), "turned three quarters": (1, -1)}
SHOWS = re.compile(r"glass|pane|fence|iron_bars|ladder|web$|barrier|trapdoor")          # a player behind these can be seen


class Ground:
    """Where players can stand, and where they get from there."""

    def __init__(self, tile, regions, name_of, jump=0):
        one = reach.Map(tile, name_of)
        self.width, self.height, self.depth, self.area = one.width, one.height, one.depth, one.area
        for wall in (r for r in regions if r["kind"] == "wall"):
            for x, z in myregions._floor(wall):
                one.fill(one.stops, x, wall["pos"][1], z, wall["size"][1])
        # empty layers on top, so the highest ground can be stood on
        self.solid = bytes(one.stops) + bytes((4 + jump) * self.area)
        self.ground = bytes(one.ground) + bytes((4 + jump) * self.area)
        self.jump, self.map = jump, one
        self.start = next((r for r in regions if r["kind"] == "start"), None)
        self.doors = [r for r in regions if r["kind"] == "door"]
        self.seen, self.out = self._walk()

    def stands(self, cell):
        a = self.area
        return cell >= a and self.ground[cell - a] and not self.solid[cell] and not self.solid[cell + a]

    def spot(self, cell):
        return cell % self.area % self.width, cell // self.area, cell % self.area // self.width

    def beside(self, cell):
        """(the cell next to it, whether that one is still in the map)"""
        x, _, z = self.spot(cell)
        return ((cell - 1, x > 0), (cell + 1, x < self.width - 1), (cell - self.width, z > 0), (cell + self.width, z < self.depth - 1))

    def steps(self, cell):
        """Where one gets to from here in one step. None for a step out of the map or into a hole."""
        a = self.area
        for there, inside in self.beside(cell):
            if not inside:
                yield None
                continue
            up = 0
            while up <= max(1, self.jump) and self.solid[there + up * a]:
                up += 1
            if up:                                                  # a step or a jump up, if there is room for one's head
                if up <= max(1, self.jump) and self.stands(there + up * a) and not any(self.solid[cell + h * a] for h in range(2, up + 2)):
                    yield there + up * a
                continue
            if self.solid[there + a]:
                continue
            while there >= a and not self.solid[there - a]:
                there -= a
            yield there if self.stands(there) else None

    def _walk(self):
        """Everything players get to from the start, and the places where a step leads out."""
        begin = [c for c in self.map.cells(self.start, 0) if self.stands(c)] if self.start else []
        seen, out, queue = set(begin), {}, deque(begin)
        while queue:
            here = queue.popleft()
            for there in self.steps(here):
                if there is None:
                    out[here] = True
                elif there not in seen:
                    seen.add(there)
                    queue.append(there)
        return seen, out


def _touching(cells, ground):
    """The cells in groups that hang together, corners and one block up or down included."""
    left, groups = set(cells), []
    while left:
        group, queue = set(), [left.pop()]
        while queue:
            here = queue.pop()
            group.add(here)
            x, y, z = ground.spot(here)
            for up in (-1, 0, 1):
                for a in (-1, 0, 1):
                    for b in (-1, 0, 1):
                        if 0 <= x + a < ground.width and 0 <= z + b < ground.depth:
                            there = ((y + up) * ground.depth + z + b) * ground.width + x + a
                            if there in left:
                                left.discard(there)
                                queue.append(there)
        groups.append(group)
    return sorted(groups, key=len, reverse=True)


def ways_out(ground):
    """Groups of places where players can leave the map, without the ones at an exit door."""
    def door(cell):
        x, _, z = ground.spot(cell)
        return any(d["pos"][0] - 1 <= x <= d["pos"][0] + d["size"][0] and d["pos"][2] - 1 <= z <= d["pos"][2] + d["size"][2] for d in ground.doors)
    return _touching([cell for cell in ground.out if not door(cell)], ground)


def from_walls(ground):
    """{every spot: how many steps it is from the nearest wall, rim or drop}"""
    far, queue = {}, deque()
    for cell in ground.seen:                                        # a spot next to a wall, a rim or a drop is 1 away
        flat = [t for t in ground.steps(cell) if t is not None and abs(t // ground.area - cell // ground.area) <= 1]
        if len(flat) < 4:
            far[cell] = 1
            queue.append(cell)
    while queue:
        here = queue.popleft()
        for there in ground.steps(here):
            if there is not None and there in ground.seen and there not in far:
                far[there] = far[here] + 1
                queue.append(there)
    return far


def rooms(ground, far):
    """[(cells, widest: blocks from the middle to the nearest wall)] of the rooms, and the cells of the corridors."""
    # the middles of rooms: what is wide enough hangs together there. Then every spot goes to the room it is closest to, as far as that is wide
    middles = _touching([cell for cell, d in far.items() if d > ROOM], ground)
    owner, queue = {}, deque()
    for number, group in enumerate(middles):
        for cell in group:
            owner[cell] = number
            queue.append((cell, 0))
    while queue:
        here, grown = queue.popleft()
        if grown >= ROOM:
            continue
        for there in ground.steps(here):
            if there is not None and there in far and there not in owner:
                owner[there] = owner[here]
                queue.append((there, grown + 1))
    found = [(set(), []) for _ in middles]
    for cell, number in owner.items():
        found[number][0].add(cell)
        found[number][1].append(far[cell])
    return [(cells, max(d)) for cells, d in found], set(far) - set(owner)


def narrowest(ground, begin, end, most=WIDEST, only=None):
    """The narrowest line between two groups of cells: its cells, or None if it is wider than `most` or there is no way."""
    begin, end = set(begin), set(end)
    where = only or ground.seen
    if not begin or not end or begin & end:
        return None
    nexts = {}

    def after(cell):
        if cell not in nexts:
            nexts[cell] = [t for t in ground.steps(cell) if t is not None and t in where]
        return nexts[cell]
    # every spot can be used by one way only: ways are added until there is no further one. `into`: the spot a way comes from, `onto`: goes to
    into, onto = {}, {}
    for count in range(most + 1):
        # a state is (cell, side): 0 as one comes in, 1 as one goes out
        came, queue, hit = {}, deque(), None
        for cell in begin:
            came[cell, 1] = None
            queue.append((cell, 1))
        while queue and hit is None:
            cell, side = state = queue.popleft()
            if side == 1:
                for there in after(cell):
                    if onto.get(cell) == there or there in begin:
                        continue
                    if (there, 0) not in came:
                        came[there, 0] = state
                        if there in end:
                            hit = (there, 0)
                            break
                        queue.append((there, 0))
                if cell in into and cell not in begin and (cell, 0) not in came:       # back through the spot itself
                    came[cell, 0] = state
                    queue.append((cell, 0))
            else:
                if cell not in into:                                                   # nobody uses it yet
                    if (cell, 1) not in came:
                        came[cell, 1] = state
                        queue.append((cell, 1))
                else:                                                                  # push that way back to where it came from
                    back = into[cell]
                    if (back, 1) not in came:
                        came[back, 1] = state
                        queue.append((back, 1))
        if hit is None:
            return sorted(cell for cell, side in came if side == 0 and (cell, 1) not in came) if count else None
        route = [hit]
        while came[route[-1]] is not None:
            route.append(came[route[-1]])
        route.reverse()
        for (a, side_a), (b, side_b) in zip(route, route[1:]):
            if side_a == 1 and side_b == 0 and a != b:
                onto_new = (a, b)
                if a not in begin:
                    onto[a] = b
                if b not in end:
                    into[b] = a
            elif side_a == 0 and side_b == 1 and a != b and into.get(a) == b:
                pass                                                                   # its new neighbours are written by the steps around it
        # tidy: follow every way again, so that only whole ways are left
        used_in, used_out = {}, {}
        for b, a in into.items():
            used_in[b] = a
        for a, b in onto.items():
            used_out[a] = b
        into = {b: a for b, a in used_in.items() if a in begin or used_out.get(a) == b}
        onto = {a: b for a, b in used_out.items() if b in end or into.get(b) == a}
    return None


def _before(ground, begin, line):
    """What players get to from the start without crossing this line."""
    seen, queue, cut = set(begin), deque(begin), set(line)
    while queue:
        for there in ground.steps(queue.popleft()):
            if there is not None and there not in seen and there not in cut:
                seen.add(there)
                queue.append(there)
    return seen


def telling(ground, begin, lines, far):
    """The lines worth naming: on both sides, up to the next one, there is ground clearly wider than the line."""
    before = {i: _before(ground, begin, line) for i, line in enumerate(lines)}
    kept = []
    for i in sorted(range(len(lines)), key=lambda i: len(lines[i])):                # the narrowest first
        order = sorted(kept + [i], key=lambda j: len(before[j]))
        parts, last = [], set()
        for j in order:
            parts.append(before[j] - last)
            last = before[j] | set(lines[j])
        parts.append(ground.seen - last)
        wide = [max((2 * far.get(c, 1) - 1 for c in part), default=0) for part in parts]
        at = order.index(i)
        if len(lines[i]) < CLEARLY * min(wide[at], wide[at + 1]):
            kept = order
    return [lines[i] for i in sorted(kept, key=lambda j: len(before[j]))]


def narrow_spots(ground, begin, end, most=WIDEST):
    """The narrowest lines from the start to the end, and between those, in the order one gets to them."""
    def between(a, b, only, depth):
        line = narrowest(ground, a, b, most, only)
        if not line or depth > 6:
            return []
        cut = set(line)
        first, queue = set(a), deque(a)                             # what is before the line
        while queue:
            for there in ground.steps(queue.popleft()):
                if there is not None and there in only and there not in first and there not in cut:
                    first.add(there)
                    queue.append(there)
        rest = only - first - cut
        away = _around(ground, cut, 5)                              # the next one should be a few blocks further
        return between(a, away & first, first, depth + 1) + [line] + between(away & rest, b, rest, depth + 1)
    return between(set(begin), set(end), set(ground.seen), 0)


def _around(ground, cells, far):
    seen, ring = set(cells), set(cells)
    for _ in range(far):
        ring = {t for c in ring for t in ground.steps(c) if t is not None and t in ground.seen and t not in seen}
        seen |= ring
    return ring


def way_through(ground, regions):
    """The way from the start past every objective, in their order, to the end: [cells]; and the places it could not get to."""
    named = list(myregions._named(regions))
    stops = []
    for step in myregions._steps(named):
        region = step[0][0]
        if region["kind"] == "lock" and region.get("link"):
            stops += [r for r in regions if r["kind"] == "key" and r.get("link") == region["link"]][:1]
        stops += [r for r, _ in step]
    ends = myregions.endings(regions) or [r for r in regions if r["kind"] == "door"][:1]
    here = next((c for c in ground.map.cells(ground.start, 0) if c in ground.seen), None) if ground.start else None
    way, missed = [here] if here is not None else [], []
    for stop in stops + ends if way else []:
        goal = {c for c in ground.map.cells(stop, 1) if c in ground.seen}
        part = _shortest(ground, way[-1], goal) if goal else None
        if part is None:
            missed.append(stop)
        else:
            way += part[1:]
    return way, missed


def _shortest(ground, begin, goal):
    if begin in goal:
        return [begin]
    came, queue = {begin: None}, deque([begin])
    while queue:
        here = queue.popleft()
        for there in ground.steps(here):
            if there is not None and there not in came:
                came[there] = here
                if there in goal:
                    way = [there]
                    while came[way[-1]] is not None:
                        way.append(came[way[-1]])
                    return way[::-1]
                queue.append(there)
    return None


def _clear(ground, a, b):
    """Whether somebody standing at a sees somebody standing at b."""
    (x, y, z), (u, v, w) = ground.spot(a), ground.spot(b)
    n = 2 * max(abs(u - x), abs(v - y), abs(w - z), 1)
    for k in range(1, n):
        p, q, r = (int(s + 0.5 + (t - s) * k / n) for s, t in ((x, u), (y + 1, v + 1), (z, w)))
        if ground.solid[(q * ground.depth + r) * ground.width + p]:
            return False
    return True


def dead_ends(ground, way):
    """[(cells around the end, steps from the main way)], the longest detour first."""
    if not way:
        return []
    far, queue = {c: 0 for c in way}, deque(dict.fromkeys(way))
    while queue:
        here = queue.popleft()
        for there in ground.steps(here):
            if there is not None and there not in far:
                far[there] = far[here] + 1
                queue.append(there)
    # from the farthest spots back: ground that hangs together grows, and where two pieces meet the shorter one was an end of its own
    near = {c: [] for c in far}
    for c in far:
        for t in ground.steps(c):
            if t is not None and t in near:
                near[c].append(t)
                near[t].append(c)
    top, up, ends = {}, {}, []

    def root(c):
        while up[c] != c:
            up[c] = up[up[c]]
            c = up[c]
        return c
    for c in sorted(far, key=far.get, reverse=True):
        up[c], top[c] = c, c
        for t in near[c]:
            if t in up:
                a, b = root(c), root(t)
                if a != b:
                    if far[top[a]] > far[top[b]]:
                        a, b = b, a                             # a ends here, b goes on
                    if far[top[a]] - far[c] >= DEAD:
                        ends.append(top[a])
                    up[a] = b
    ends += [top[c] for c in {root(c) for c in way} if far[top[c]] >= DEAD]
    kept, looks = [], dict.fromkeys(way)         # every spot of it: a passage one block wide is seen from one spot only
    for end in sorted(ends, key=far.get, reverse=True):
        x, _, z = ground.spot(end)
        close = [c for c in looks if abs(ground.spot(c)[0] - x) + abs(ground.spot(c)[2] - z) <= SEES]
        if any(_clear(ground, end, other) for other in kept) or any(_clear(ground, end, c) for c in close):
            continue                                            # the same room, or in plain sight of the way
        kept.append(end)
    return [(_reach(ground, [end], 3), far[end]) for end in kept]


def pacing(ground, regions, way):
    """The way in stretches: [{"kind": fight, calm, empty or short, "from", "to" (blocks from the start), "cells", "what"}]"""
    fights = [r for r in regions if r["kind"] in ("mobs", "fight", "ambush") and r["mobs"]]
    met = {}                                                    # each fight counts the first time only

    def at(cell):
        x, y, z = ground.spot(cell)
        for n, r in enumerate(fights):
            wide = 0 if r["kind"] == "ambush" else NOTICE
            if (r["pos"][0] - wide <= x < r["pos"][0] + r["size"][0] + wide and r["pos"][2] - wide <= z < r["pos"][2] + r["size"][2] + wide
                    and r["pos"][1] - 2 <= y < r["pos"][1] + max(3, r["size"][1])):
                return n
        return None
    parts = []
    for n, cell in enumerate(way):
        found = at(cell)
        if found is not None and met.setdefault(found, len(parts)) not in (len(parts), len(parts) - 1):
            found = None                                        # beaten by now
        if not parts or parts[-1]["fight"] != found:
            if found is not None and met[found] != len(parts):
                met[found] = len(parts)
            parts.append({"fight": found, "from": n, "to": n, "cells": []})
        parts[-1]["to"] = n
        parts[-1]["cells"].append(cell)
    for n, part in enumerate(parts):
        long = part["to"] - part["from"] + 1
        if part["fight"] is not None:
            r = fights[part["fight"]]
            count = sum(m["count"] for m in r["mobs"]) * (r.get("waves") or 1)
            part.update(kind="fight", what=f"{ {'mobs': 'mobs', 'fight': 'a fight', 'ambush': 'an ambush'}[r['kind']]}, {count} in all")
        elif 0 < n < len(parts) - 1 and long < BREATH:
            part.update(kind="short", what="hardly a break")
        else:
            part.update(kind="empty" if long >= EMPTY else "calm", what="a long way with nothing" if long >= EMPTY else "calm")
    return parts


def hidden(ground, tile, name_of):
    """{one of SIDES: the cells where a player is wholly behind something}"""
    blocks = reach._blocks(tile, lambda n: "flower" if SHOWS.search(name_of(n) or "") else name_of(n), False)
    pad = int(CAMERA_UP * SLOPE) + 2
    wide, deep, area = ground.width + 2 * pad, ground.depth + 2 * pad, ground.area
    rows = bytearray(wide * pad)
    for y in range(ground.height):
        if y:
            rows += bytes(wide * 2 * pad)
        for z in range(ground.depth):
            rows += bytes(pad) + blocks[y * area + z * ground.width:y * area + (z + 1) * ground.width] + bytes(pad)
    whole = int.from_bytes(rows, "little")
    out = {}
    for side, (a, b) in SIDES.items():
        behind = -1
        for body in (0.4, 1.6):                                 # the feet and the head have to be behind something
            cells = dict.fromkeys((int(pad + 0.5 + a * SLOPE * t) - pad, int(body + t), int(pad + 0.5 + b * SLOPE * t) - pad)
                                  for t in (k / 8 for k in range(CAMERA_UP * 8)))
            taken = 0
            for x, y, z in cells:
                if (x, y, z) not in ((0, 0, 0), (0, 1, 0)):
                    by = 8 * ((y * deep + z) * wide + x)
                    taken |= whole >> by if by >= 0 else whole << -by
            behind &= taken
        found = behind.to_bytes(2 * len(rows) + 1, "little", signed=False) if behind > 0 else bytes(len(rows))
        place = lambda c: (c // area * deep + c % area // ground.width + pad) * wide + c % ground.width + pad
        out[side] = [c for c in ground.seen if place(c) < len(found) and found[place(c)]]
    return out


def _reach(ground, cells, far):
    """These cells and what is up to so many steps away."""
    seen, ring = set(cells), set(cells)
    for _ in range(far):
        ring = {t for c in ring for t in ground.steps(c) if t is not None and t in ground.seen and t not in seen}
        seen |= ring
    return seen


def look(tile, regions, name_of, jump=0):
    """Everything at once: {"ground", "rooms", "corridors", "narrow", "out"}"""
    ground = Ground(tile, regions, name_of, jump)
    far = from_walls(ground)
    found, corridors = rooms(ground, far)
    ends = [r for r in regions if r["kind"] in ("finish", "exitgate")] or [r for r in regions if r["kind"] == "door"]
    begin = {c for c in ground.map.cells(ground.start, 0) if c in ground.seen} if ground.start else set()
    end = {c for r in ends[:1] for c in ground.map.cells(r, 1) if c in ground.seen}
    if end:                                             # not the ring right around the start or the end
        begin = _reach(ground, begin, 3) - end
        end = _reach(ground, end, 3) - begin
    return {"ground": ground, "rooms": found, "corridors": corridors,
            "narrow": telling(ground, begin, narrow_spots(ground, begin, end), far) if end else [],
            "out": ways_out(ground), "end": bool(end)}


def sentences(found):
    ground, out = found["ground"], []
    middle = lambda cells: [round(sum(v) / len(cells)) for v in zip(*map(ground.spot, cells))]
    if not ground.start:
        return ["The map has no Player start, so there is nowhere to begin."]
    out.append(f"{len(ground.seen)} spots can be walked on. {len(found['rooms'])} rooms, {len(found['corridors'])} spots in corridors.")
    for number, (cells, far) in enumerate(sorted(found["rooms"], key=lambda room: -len(room[0]))[:MOST], 1):
        x, y, z = middle(cells)
        out.append(f"Room {number}: around {x}, {z}, {len(cells)} spots, about {2 * far - 1} blocks across.")
    if len(found["rooms"]) > MOST:
        out.append(f"And {len(found['rooms']) - MOST} smaller rooms.")
    if not found["end"]:
        out.append("No end can be walked to, so narrow spots were not looked for.")
    for line in found["narrow"]:
        x, y, z = middle(line)
        out.append(f"Narrow spot: {len(line)} wide, around {x}, {z}. Everybody has to pass here.")
    for group in found["out"]:
        x, y, z = middle(group)
        out.append(f"Way out: {len(group)} spots around {x}, {z}, height {y}, where nothing stops players.")
    if not found["out"]:
        out.append("No way out of the map was found" + (f", also with jumps of {ground.jump} blocks." if ground.jump else "."))
    return out


def check(tile, regions, name_of, what, jump=0):
    """One of the Designer's checks: {"notes": [{"text", "at"}], "marks": [{"kind", "label", "cells": [x, y, z, x, ...]}], "bar": ...}"""
    if not any(r["kind"] == "start" for r in regions):
        return {"notes": [{"text": "This map has no Player start, so there is nowhere to begin."}], "marks": []}
    middle = lambda cells: [round(sum(v) / len(cells), 1) for v in zip(*map(ground.spot, cells))]
    flat = lambda cells: [v for cell in cells for v in ground.spot(cell)]
    notes, marks = [], []
    note = lambda text, cells=None: notes.append({"text": text, **({"at": middle(cells)} if cells else {})})
    mark = lambda kind, cells, label="": marks.append({"kind": kind, "label": label, "cells": flat(cells)})
    if what in ("rooms", "narrow"):
        found = look(tile, regions, name_of, jump)
        ground = found["ground"]
        if what == "rooms":
            for number, (cells, far) in enumerate(sorted(found["rooms"], key=lambda room: -len(room[0])), 1):
                mark(f"room{number % 6}", cells, f"Room {number}")
                if number <= MOST:
                    note(f"Room {number}: about {2 * far - 1} blocks across", cells)
            if len(found["rooms"]) > MOST:
                note(f"And {len(found['rooms']) - MOST} smaller ones")
            if found["corridors"]:
                mark("corridor", found["corridors"])
        else:
            for line in found["narrow"]:
                mark("narrow", line, f"{len(line)} wide")
                note(f"{len(line)} {'block' if len(line) == 1 else 'blocks'} wide. Everybody passes here", line)
            if not found["end"]:
                note("No end can be walked to, so there is no way to look along. Add an End point or an Exit door")
            elif not found["narrow"]:
                note("None. The way is wide everywhere")
        return {"notes": notes, "marks": marks}
    ground = Ground(tile, regions, name_of, jump)
    if what == "out":
        groups = ways_out(ground)
        for group in groups:
            mark("out", group, "way out")
        for group in groups[:MOST]:
            note(f"{len(group)} {'spot' if len(group) == 1 else 'spots'} where nothing stops players", group)
        if len(groups) > MOST:
            note(f"And {len(groups) - MOST} more")
        if not groups:
            note("None found" + (f", also with jumps of {jump} blocks" if jump else ""))
    elif what == "hidden":
        sides = hidden(ground, tile, name_of)
        best = min(sides, key=lambda side: len(sides[side]))
        for side, cells in sides.items():
            share = 100 * len(cells) / max(1, len(ground.seen))
            notes.append({"text": f"The map {side}: {share:.0f}% hidden" + (" (the least)" if side == best and share >= 0.5 else ""), "side": side})
            marks.append({"kind": "hidden", "label": "", "side": side, "cells": flat(cells)})
    else:
        way, missed = way_through(ground, regions)
        ending = bool(myregions.endings(regions) or [r for r in regions if r["kind"] == "door"])
        for stop in missed:
            note(f"{reach.NAMES.get(stop['kind'], 'Exit door' if stop['kind'] == 'door' else stop['kind'].title())} can't be walked to")
        if what == "secrets":
            found = dead_ends(ground, way)
            mark("way", way)
            for number, (cells, steps) in enumerate(found, 1):
                mark("secret", cells, f"Dead end {number}")
                if number <= MOST:
                    note(f"Dead end {number}: {2 * steps} blocks of detour", cells)
            if len(found) > MOST:
                note(f"And {len(found) - MOST} shorter ones")
            if not found:
                note("None that can't be seen from the main way")
        else:
            parts = pacing(ground, regions, way)
            for part in parts:
                mark("pace " + part["kind"], part["cells"])
                if part["kind"] != "calm":
                    note(f"{part['from']} to {part['to']}: {part['what']}", part["cells"])
            if not any(part["kind"] == "fight" for part in parts):
                note("There are no fights on the way")
            if not ending:
                note("This map has no end to walk to")
            return {"notes": notes, "marks": marks, "long": len(way), "bar": [[p["kind"], p["to"] - p["from"] + 1, p["what"]] for p in parts]}
    return {"notes": notes, "marks": marks}


def picture(found, path, zoom=6):
    from PIL import Image
    ground = found["ground"]
    image = Image.new("RGB", (ground.width, ground.depth), (25, 25, 30))
    dot = lambda cell, color: image.putpixel((ground.spot(cell)[0], ground.spot(cell)[2]), color)
    for z in range(ground.depth):
        for x in range(ground.width):
            if any(ground.ground[(y * ground.depth + z) * ground.width + x] for y in range(ground.height)):
                image.putpixel((x, z), (70, 70, 78))
    for cell in ground.seen:
        dot(cell, (150, 150, 160))
    colors = [(94, 166, 118), (92, 140, 196), (196, 164, 84), (156, 112, 184), (84, 172, 172), (190, 130, 100)]
    for number, (cells, _) in enumerate(found["rooms"]):
        for cell in cells:
            dot(cell, colors[number % len(colors)])
    for group in found["out"]:
        for cell in group:
            dot(cell, (230, 60, 60))
    for line in found["narrow"]:
        for cell in line:
            dot(cell, (255, 255, 255))
    image.resize((ground.width * zoom, ground.depth * zoom), 0).save(path)


def main():
    here = Path(__file__).resolve().parent
    home = Path(sys.argv[1])
    home = home if home.is_dir() else here.parent / "Projects" / "Maps" / sys.argv[1]
    jump = next((int(v.partition("=")[2]) for v in sys.argv[2:] if v.startswith("jump=")), 0)
    names = {int(k): v for k, v in json.loads((here / "blockids.json").read_text(encoding="utf-8"))["names"].items()}
    tile = json.loads((home / "objectgroup.json").read_text(encoding="utf-8"))["objects"][0]
    found = look(tile, myregions.load(home), names.get, jump)
    print("\n".join(sentences(found)))
    for what in ("secrets", "pacing", "hidden"):
        if what in sys.argv[2:]:
            print(what.title() + ":", *(n["text"] + (f"  (around {n['at'][0]:.0f}, {n['at'][2]:.0f})" if n.get("at") else "")
                                         for n in check(tile, myregions.load(home), names.get, what, jump)["notes"]), sep="\n  ")
    for path in (v for v in sys.argv[2:] if v.endswith(".png")):
        picture(found, path)


if __name__ == "__main__":
    main()
