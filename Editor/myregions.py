"""Regions made in the Designer for a map of the user's own, kept in the map's folder as regions.json.

The map's own files stay as they were made: these are added to the tile and to the level when the map is built.
"""
import copy
import csv
import io
import json
import struct
from collections import Counter

import edits

KINDS = ("", "mobs", "fight", "finish", "start", "door", "checkpoint", "death",     # "": not chosen yet
         "ambush", "gate", "lever", "beacon", "key", "lock", "exitgate", "loot", "freeze", "wall", "reward")
WITH_MOBS = ("mobs", "fight", "ambush")
WITH_LINK = ("fight", "ambush", "gate", "lever", "beacon", "key", "lock", "reward")     # a letter ties these together
SWITCHES = ("lever", "beacon")
LETTERS = "ABCDEFGH"
# the game's own words for an objective
TITLE, FIGHT_TEXT, FINISH_TEXT = "name_the_escape", "description_survice", "description_find_the_exit"
KEY_TEXT = {"gold": "description_find_the_gold_key", "silver": "description_find_the_silver_key"}
# words the game's list has none of, added to it by every map that uses them (see words())
TABLE = "Decor/Text/creeperwoodsLabels.csv"
WORDS = {
    "designer_lever": "Pull the Lever", "designer_levers": "Pull the Levers",
    "designer_button": "Press the Button", "designer_buttons": "Press the Buttons",
    "designer_beacon": "Light the Beacon", "designer_beacons": "Light the Beacons",
    "designer_bell": "Ring the Bell", "designer_bells": "Ring the Bells",
    "designer_book": "Read the Book", "designer_books": "Read the Books",
}

# Gates. The game turns one to fit its opening, and there is a blueprint for each width it comes in. The levels name
# that blueprint; or, for gates of several widths, the name without "_<width>", which the game then adds itself.
# look: (name, {width: blueprint}, the name without a width or None)
_ICE, _JUNGLE = "Decor/Prefabs/_Creepingwinter_Structures/Ice_DesignAssets/", "Decor/Prefabs/DingyJungle/Jungle_DesignAssets/"
GATES = {
    "door": ("Iron bars", {w: f"Decor/Prefabs/Door/BP_Door_{w}" for w in (3, 5, 6, 9, 11, 27)}, "Decor/Prefabs/Door/BP_Door"),
    "slab": ("Stone slab", {5: "Decor/Prefabs/Door/BP_StoneDoorDown_5"}, None),
    "stone": ("Stone door", {7: "Decor/Prefabs/Door/BP_StoneDoor_7"}, None),
    "snow": ("Snowy bars", {w: f"{_ICE}BP_DoorWinter_{w}" for w in (5, 9)}, _ICE + "BP_DoorWinter"),
    "ice": ("Ice", {w: f"{_ICE}BP_Gate_Ice_x{w}" for w in (5, 9)}, None),
    "bamboo": ("Bamboo", {w: f"{_JUNGLE}BP_Gate_BB_Bamboo_x{w}" for w in (5, 9)}, None),
    "temple": ("Jungle temple", {w: f"{_JUNGLE}Overgrown_Temple/BP_OT_Door_{w}x" for w in (5, 9)}, None),
}
# These have nothing in them for shutting, so once open they stay open: no use as a trap.
STAYS_OPEN = ("slab", "stone")
# What players use to open one. look: (name, blueprint, the objective's words for one)
LEVERS = {
    "lever": ("Lever on a wall", "Decor/Prefabs/GuideBeacon/BP_DoorLever", "designer_lever"),
    "button": ("Floor button, temple", _JUNGLE + "BP_Button_Temple", "designer_button"),
    "crank": ("Drawbridge lever", "Decor/Prefabs/DrawBridge_Switch/BP_Switch_Drawbridge", "designer_lever"),
    "bell": ("Town bell", "Decor/Prefabs/TownBell/BP_Townbell", "designer_bell"),
    "book": ("Magic book", "Decor/Prefabs/_Interactables/MagicBook/BP_MagicBook", "designer_book"),
}
# No longer offered: the ice floor button (BP_Button_LS_Rune_Beacon). A rune beacon of the Lost Settlement switches it on; alone
# it is invisible and can't be pressed, so the map could not be finished (seen in the game, 2026-12-25). Old maps get another.
GONE = {"rune": "button"}
BEACONS = {"beacon": ("Guide beacon", "Decor/Prefabs/GuideBeacon/BP_GuideBeacon", "designer_beacon")}
# Locked gates (9 wide) and exit gates (3 wide). The game never turns these, so each only fits an opening that runs
# one way, "x" or "z". That holds because level() has the game leave the map unturned. look: (name, blueprint, runs, key)
_DOOR = "Decor/Prefabs/DoorExit/"
LOCKS = {
    "gold-desert": ("Gold, desert temple", _DOOR + "BP_DoorLocked_Gold_DesertTemple", "x", "gold"),
    "gold-canyon": ("Gold, canyon", _DOOR + "BP_DoorLocked_Gold_CactiCanyon", "z", "gold"),
    "gold-halls": ("Gold, highblock halls", _DOOR + "BP_DoorLocked_Gold_HighblockHalls", "z", "gold"),
    "gold-fortress": ("Gold, fortress", _DOOR + "BP_DoorLocked_Gold_LonelyFortress", "z", "gold"),
    "diamond-canyon": ("Diamond, canyon", _DOOR + "BP_DoorLocked_Silver_CactiCanyon", "x", "silver"),
    "diamond-desert": ("Diamond, desert temple", _DOOR + "BP_DoorLocked_Silver_DesertTemple", "z", "silver"),
}
EXITS = {
    "desert": ("Desert temple", _DOOR + "BP_DoorExit_DT", "x", None),
    "pumpkin": ("Pumpkin pastures", _DOOR + "BP_DoorExit_PP", "x", None),
    "desert-z": ("Desert temple", _DOOR + "BP_DoorExit_DT_Rot", "z", None),
    "woods": ("Creeper woods", _DOOR + "BP_DoorExit_CW", "z", None),
    "mines": ("Redstone mines", _DOOR + "BP_DoorExit_RM", "z", None),
    "swamp": ("Soggy swamp", _DOOR + "BP_DoorExit_SS", "z", None),
    "canyon": ("Cacti canyon", _DOOR + "BP_DoorExit_CC", "z", None),
}
# The chest an ambush leaves when it is beaten. look: (name, blueprint)
REWARDS = {
    "fancy": ("Fancy chest", "Decor/Prefabs/RewardChest/BP_FancyChest_Reward"),
    "wooden": ("Wooden chest", "Decor/Prefabs/RewardChest/BP_WoodenChest_Reward"),
}
LOOKS = {"gate": GATES, "lever": LEVERS, "beacon": BEACONS, "lock": LOCKS, "exitgate": EXITS, "reward": REWARDS}
# What the game shows once, in the middle of an ambush, as it starts. key: (name, blueprint)
BURSTS = {
    "ice": ("Ice", "/Game/Actors/Ice/BP_Ice_ArenaBattle"),
    "vines": ("Vines", "/Game/Actors/Jungle/BP_Jungle_ArenaBattle"),
    "water": ("Water", "/Game/Actors/Oceans/BP_Ocean_ArenaBattle_OutofWater"),
    "wind": ("Whirlwind", "/Game/Content_DLC3/Actors/Mountains/BP_Mountain_ArenaBattle"),
}
FIXED = ("lever", "lock", "exitgate", "reward")               # face the same way whatever the region
WATER = 9


def looks():
    """What the page needs to know about each look: {kind: [{"key", "name", "asset", ...}]}. A gate has "widths",
    {width: blueprint}, in place of "asset", and "mixes" when gates of several widths can open together."""
    out = {}
    for kind, table in LOOKS.items():
        out[kind] = [{"key": key, "name": look[0],
                      **({"widths": look[1], "mixes": bool(look[2]), "shuts": key not in STAYS_OPEN} if kind == "gate"
                         else {"asset": look[1]}),
                      **({"runs": look[2], "color": look[3]} if kind in ("lock", "exitgate") else {})}
                     for key, look in table.items()]
    return out


def blueprints():
    """Every blueprint a look can have."""
    return {asset for table in LOOKS.values() for look in table.values()
            for asset in (look[1].values() if isinstance(look[1], dict) else [look[1]])}


def wide(region):
    return max(region["size"][0], region["size"][2])


def along(region):
    """Which way an opening runs: its longer side."""
    return "x" if region["size"][0] >= region["size"][2] else "z"


def fitted(gate, widths):
    """The width a gate is built in: its opening's, or the next one up that its style has (else its widest). A width the
    style doesn't have is a gate that isn't in the game, and then the whole ambush or fight would be missing."""
    return min((w for w in widths if w >= wide(gate)), default=max(widths))


def look_of(region):
    """The (name, blueprint, ...) a region has. One that only fits openings running the other way gives its place to
    the first that fits, of the same colour if there is one. "turn": the user says it stood crosswise."""
    table = LOOKS[region["kind"]]
    look = table.get(GONE.get(region.get("look"), region.get("look"))) or next(iter(table.values()))
    if region["kind"] not in ("lock", "exitgate"):
        return look
    runs = along(region)
    if region.get("turn"):
        runs = "z" if runs == "x" else "x"
    if look[2] == runs:
        return look
    return next(other for other in table.values() if other[2] == runs and other[3] == look[3])


def load(home):
    path = home / "regions.json"
    found = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else []
    return [region for region in found if region.get("kind") != "chest"]      # chests are not in 0.1 (see README)


def save(home, regions):
    fresh = home / "regions.tmp"
    fresh.write_text(json.dumps(regions, indent=2), encoding="utf-8")
    edits.swap_in(fresh, home / "regions.json")


def adopt(home):
    """Maps made before the player start and the door were regions of their own had them in the tile file, where they
    could only be moved. Turn them into made Player start and Exit door regions (unless the map has one already) and
    take them out of the tile file."""
    path = home / "objectgroup.json"
    document = json.loads(path.read_text(encoding="utf-8"))
    tile = document["objects"][0]
    areas, doors = tile.get("regions", []), tile.get("doors", [])
    old = [area for area in areas if area.get("name") == "playerstart"]
    if not old and not doors:
        return
    made = load(home)
    if old and not has_start(home):
        made.insert(0, {"kind": "start", "pos": list(old[0]["pos"]), "size": list(old[0]["size"]), "mobs": []})
    if doors and not has_door(home):
        made.extend({"kind": "door", "pos": list(door["pos"]), "size": list(door["size"]), "mobs": []} for door in doors)
    save(home, made)
    tile["regions"] = [area for area in areas if area.get("name") != "playerstart"]
    tile["doors"] = []
    backup = home / "objectgroup.before-player-start.json"            # kept, in case the old file is wanted
    if not backup.exists():
        backup.write_bytes(path.read_bytes())
    fresh = home / "objectgroup.tmp"
    fresh.write_text(json.dumps(document), encoding="utf-8")
    edits.swap_in(fresh, path)


def has_start(home):
    return any(region["kind"] == "start" for region in load(home))


def has_door(home):
    return any(region["kind"] == "door" for region in load(home))


def clean(regions, size, types):
    """What the page sent, held to what the map can take. `size` is the tile's, `types` every mob there is."""
    out = []
    for region in list(regions)[:200]:
        kind = region.get("kind", "")
        if kind not in KINDS:
            raise ValueError(f"no region type called {kind}")
        extent = [max(1, min(size[i], int(region["size"][i]))) for i in range(3)]
        pos = [max(0, min(size[i] - extent[i], int(region["pos"][i]))) for i in range(3)]
        mobs = []
        for mob in region.get("mobs", [])[:12] if kind in WITH_MOBS else []:
            if mob.get("type") not in types:
                raise ValueError(f"no mob called {mob.get('type')}")
            mobs.append({"type": mob["type"], "count": max(1, min(30, int(mob.get("count", 1))))})
        made = {"kind": kind, "pos": pos, "size": extent, "mobs": mobs}
        if kind in LOOKS:
            look = GONE.get(region.get("look"), region.get("look"))
            made["look"] = look if look in LOOKS[kind] else next(iter(LOOKS[kind]))
        if kind in WITH_LINK and region.get("link") in tuple(LETTERS):
            made["link"] = region["link"]
        if kind in ("lock", "exitgate") and region.get("turn"):
            made["turn"] = True
        if kind == "gate" and region.get("trap"):       # with an ambush: open until it starts
            made["trap"] = True
        if kind == "ambush":
            made["waves"] = max(1, min(8, int(region.get("waves", 1))))
            if region.get("pause"):                     # seconds from one wave to the next; 1 without it
                made["pause"] = max(1, min(60, int(region["pause"])))
            if region.get("after"):                     # an objective, begun by the one before it
                made["after"] = True
            if region.get("burst") in BURSTS:
                made["burst"] = region["burst"]
            if region.get("boss"):                      # to the game a boss fight, which has music of its own
                made["boss"] = True
        out.append(made)
    return out


def _named(regions):
    """Each region with the name the game will know it by."""
    seen = Counter()
    for region in regions:
        seen[region["kind"]] += 1
        yield region, f"made_{region['kind']}_{seen[region['kind']]}"


def _area(kind, name, tags, region):
    return {"type": kind, "name": name, "tags": tags, "locked": False,
            "pos": list(region["pos"]), "size": list(region["size"])}


def _spot(region):
    """One block in the middle of a region's floor: where the game puts an object."""
    (x, y, z), (sx, _, sz) = region["pos"], region["size"]
    return {"pos": [x + (sx - 1) // 2, y, z + (sz - 1) // 2], "size": [1, 1, 1]}


def _widened(gate, regions, size):
    """The gate with the width it is built in, in the middle of its opening and inside the map."""
    to, k = fitted(gate, _group_look(gate, regions)[1]), 0 if along(gate) == "x" else 2
    if to == wide(gate) or to > size[k]:
        return gate
    pos, extent = list(gate["pos"]), list(gate["size"])
    pos[k], extent[k] = max(0, min(size[k] - to, pos[k] + (extent[k] - to) // 2)), to
    return {**gate, "pos": pos, "size": extent}


def _opening(region):
    """A gate's region as the game's own are: as wide as the opening, one block deep and one high."""
    (x, y, z), (sx, _, sz) = region["pos"], region["size"]
    if along(region) == "x":
        return {"pos": [x, y, z + (sz - 1) // 2], "size": [sx, 1, 1]}
    return {"pos": [x + (sx - 1) // 2, y, z], "size": [1, 1, sz]}


def _walled(tile, regions):
    """The tile with these regions in its list of invisible walls: a column on each block of floor, as four numbers of
    two bytes, x, y, z and how high. (A region tagged "boundary-force", which the game's maps also have, stops nobody.)"""
    old = edits.unpack(tile["boundaries"]) if tile.get("boundaries") else b""
    new = [struct.pack(">4H", x, region["pos"][1], z, region["size"][1]) for region in regions
           for x, z in _floor(region)]
    return {**tile, "boundaries": edits.pack(old + b"".join(new))} if new else tile


def _floor(region):
    (x, _, z), (sx, _, sz) = region["pos"], region["size"]
    return [(a, b) for a in range(x, x + sx) for b in range(z, z + sz)]


def _iced(tile, region):
    """The tile with water for a Freezing water region, and the region's place in it. In the game's maps the water is
    in the region itself. One drawn on dry ground, or on top of water, goes a block down, and the ground there turns
    to water."""
    (x, y, z), (sx, sy, sz) = region["pos"], region["size"]
    width, height, depth = tile["size"]
    raw = edits.unpack(tile["blocks"])
    step = 2 if len(raw) > 2 * width * height * depth else 1
    at = [((b * depth + c) * width + a) * step for b in range(y, y + sy) for a, c in _floor(region)]
    if y == 0 or any(int.from_bytes(raw[i: i + step], "big") in (8, WATER) for i in at):
        return tile, region
    # planes: the water counts as the top of its column, and one stands a block lower in it, both as in the game's maps
    out = edits.set_blocks(tile, {f"{a},{y - 1},{c}": [WATER, 0] for a, c in _floor(region)})
    walk = bytearray(edits.unpack(tile["walkable-plane"])) if "walkable-plane" in tile else bytearray()
    if len(walk) == width * depth:
        for a, c in _floor(region):
            if walk[c * width + a] == y:
                walk[c * width + a] = y - 1
        out = {**out, "walkable-plane": edits.pack(walk)}
    return out, {**region, "pos": [x, y - 1, z], "size": [sx, 1, sz]}


def crowded(tile):
    """Whether a tile has spots tagged "arena" of its own, as one brought in from the old Mod Kit can."""
    return any("arena" in str(area.get("tags", "")).lower().replace(" ", "").split(",") for area in tile.get("regions", []))


def _pinned(regions, others=False):
    """With several ambushes in a map, each needs a spot of its own for its mobs: the game picks among every spot
    tagged "arena" in the tile, whichever ambush that is. others: the tile has such spots that aren't ours."""
    fights = sum(region["kind"] == "ambush" and bool(region["mobs"]) for region in regions)
    return fights > 1 or others and fights == 1


def _shown(regions):
    """The ambush whose place the game shows. A tile has one point for the effects and diamonds of all its ambushes: its
    first "arena" spot. An objective needs it most, then the first ambush with an effect."""
    fights = [region for region in regions if region["kind"] == "ambush" and region["mobs"]]
    return next((region for region in fights if region.get("after")),
                next((region for region in fights if region.get("burst")), None))


def _mob_spot(name):
    return name.replace("made_", "mobs_", 1)


def place(tile, regions):
    """The tile with the made regions in it."""
    pinned = _pinned(regions, crowded(tile))
    tile = _walled(tile, [region for region in regions if region["kind"] == "wall"])
    areas = [dict(area) for area in tile.get("regions", [])]
    doors = [dict(door) for door in tile.get("doors", [])]
    if any(region["kind"] == "start" for region in regions):
        areas = [area for area in areas if area.get("name") != "playerstart"]       # the new one replaces it
    begin = next((region for region in regions if region["kind"] == "start"), None)
    for region, name in _named(regions):
        kind = region["kind"]
        if kind == "mobs":
            # as the game stands one mob on one spot: a marker named after it and tagged "fixed"
            each = [mob["type"] for mob in region["mobs"] for _ in range(mob["count"])]
            if each:
                spots = edits.markers(_area("spawn", "", "fixed", region), len(each))
                areas.extend({**spot, "name": mob} for mob, spot in zip(each, spots))
        elif kind == "fight" and region["mobs"]:
            areas.append(_area("spawn", name, "nodefaultspawn", region))
        elif kind == "finish":
            areas.append(_area("trigger", name, "", region))
        elif kind == "start" and region is begin:       # the game would take the first too, and its own maps have one
            areas.append(_area("trigger", "playerstart", "playerstart", region))
        elif kind == "door":
            doors.append({"name": f"exit{len(doors)}", "pos": list(region["pos"]), "size": list(region["size"]), "tags": ""})
        elif kind in ("checkpoint", "death"):
            areas.append(_area("trigger", kind, kind, region))
        elif kind == "freeze":
            tile, region = _iced(tile, region)
            areas.append(_area("trigger", kind, kind, region))
        elif kind == "loot":
            areas.append(_area("loot", "", "", region))
        elif kind == "gate":
            areas.append(_area("trigger", name, "", _opening(_widened(region, regions, tile["size"]))))
        elif kind in ("lever", "beacon", "key", "lock", "exitgate", "reward"):
            areas.append(_area("trigger", name, "", _spot(region)))
        elif kind == "ambush" and region["mobs"]:
            if not region.get("after"):
                areas.append(_area("trigger", name, "", region))        # stepping in here starts it
            if pinned:
                areas.append(_area("spawn", _mob_spot(name), "nodefaultspawn", _spot(region)))
            # its mobs come out of spawn spots tagged "arena" (the game's are 2 by 1 by 2)
            (x, y, z), (sx, _, sz) = region["pos"], region["size"]
            for spot in edits.markers(_area("spawn", "", "arena", region), 4):
                spot["size"] = [min(2, sx), 1, min(2, sz)]
                spot["pos"] = [min(spot["pos"][0], x + sx - spot["size"][0]), y,
                               min(spot["pos"][2], z + sz - spot["size"][2])]
                areas.append(spot)
    shown = _shown(regions)
    if crowded(tile) and pinned and not shown:          # or the game would show it at one of the tile's own spots
        shown = next(region for region in regions if region["kind"] == "ambush" and region["mobs"])
    if shown and (shown.get("burst") or pinned):
        areas.insert(0, _area("spawn", "", "arena", _spot(shown)))
    return {**tile, "regions": areas, "doors": doors}


def _steps(named):
    """The objectives in order, each as its [(region, name)]: switches with the same letter and look are one."""
    steps, together = [], {}
    for region, name in named:
        kind = region["kind"]
        if kind in SWITCHES and region.get("link"):
            key = kind, region["link"], look_of(region)
            if key in together:
                together[key].append((region, name))
                continue
            steps.append(together.setdefault(key, [(region, name)]))
        elif (kind in SWITCHES or kind == "lock" or kind == "fight" and region["mobs"]
              or kind == "ambush" and region.get("after") and region["mobs"]):
            steps.append([(region, name)])
    return steps


def walked_into(regions):
    """{letter: the ambush that opens its gate or leaves its chest}, of those that start when a player steps in: the
    last one made, when several have the letter."""
    return {region["link"]: region for region in regions if region["kind"] == "ambush" and region["mobs"]
            and not region.get("after") and region.get("link")}


def _traps(regions):
    """The letters whose gates are open until their ambush starts."""
    last = {step[0][0]["link"]: step[0][0]["kind"] for step in _steps(list(_named(regions)))
            if step[0][0]["kind"] != "lock" and step[0][0].get("link")}
    return {region["link"] for region in regions if region["kind"] == "gate" and region.get("trap") and region.get("link")
            and last.get(region["link"], "ambush") == "ambush" and (region["link"] in last or region["link"] in walked_into(regions))}


def endings(regions):
    """The last objectives, in the order made. The game wants every one of them."""
    return [region for region in regions if region["kind"] in ("finish", "exitgate")]


def _group_look(gate, regions):
    """Gates with one letter open together, and all have the look of the first."""
    return look_of(next((region for region in regions if region["kind"] == "gate" and gate.get("link")
                         and region.get("link") == gate["link"]), gate))


def _groups(region):
    """The mobs of a fight or of one wave. With several kinds each has its number as "min" and "max", as the game's own
    mixed groups do: with only a "weight", the numbers would be odds."""
    counts = Counter()
    for mob in region["mobs"]:
        counts[mob["type"]] += mob["count"]
    return [{"type": kind, "weight": count, **({"min": count, "max": count} if len(counts) > 1 else {})}
            for kind, count in counts.items()]


def _gates(named, letter):
    """The gates with a letter: ([where they are], the one blueprint they share)."""
    found = [(region, name) for region, name in named if region["kind"] == "gate" and region.get("link") == letter]
    if not found:
        return [], None
    _, widths, bare = look_of(found[0][0])
    sizes = [fitted(region, widths) for region, _ in found]
    asset = bare if bare and len(set(sizes)) > 1 else widths[sizes[0]]
    return [f"*.*.{name}" for _, name in found], asset


def notes(regions):
    """What is missing for the gates, keys and switches to work, one sentence each."""
    out = []
    of = lambda *kinds: [region for region in regions if region["kind"] in kinds]
    # a fight or ambush without mobs is left out, so it opens nothing
    openers = {region.get("link") for region in of("fight", "ambush", *SWITCHES)
               if region["kind"] in SWITCHES or region["mobs"]}
    for region in of("fight", "ambush", "mobs"):
        if not region["mobs"]:
            title = {"fight": "Fight", "ambush": "Ambush"}.get(region["kind"], "Mobs standing here")
            title = f"{title} {region.get('link') or ''}".strip()
            out.append(f"\"{title}\" has no mobs, so it was left out.")
    if len(of("start")) > 1:
        out.append("Only one Player start can be used: the first one made.")
    traps = _traps(regions)
    for region in of("gate"):
        letter = region.get("link")
        title = f"Gate {letter}" if letter else "A gate"
        if not letter or letter not in openers:
            out.append(f"{title} has nothing to open it. Give a lever, beacon or fight the same letter.")
        style, widths, mixes = _group_look(region, regions)
        if wide(region) not in widths:
            out.append(f"{title} is {wide(region)} wide, and that style comes {_either(widths)} wide. It got the "
                       f"{fitted(region, widths)} wide one.")
        elif not mixes and any(other.get("link") == letter and wide(other) != wide(region) for other in of("gate")):
            out.append(f"{title}: gates that open together in that style must be equally wide.")
        if letter in traps and style in [GATES[key][0] for key in STAYS_OPEN]:
            traps.remove(letter)                        # once for a letter
            out.append(f"{title} stays open during its ambush. The {style} style can't shut, so choose another one.")
    keys = {region.get("link") for region in of("key")}
    for region in of("lock"):
        letter = region.get("link")
        if not letter or letter not in keys:
            out.append(f"Locked gate {letter or ''}".strip() + " has no key. Add a Key region with the same letter.")
    taken = set()
    for region in of("reward"):
        letter = region.get("link")
        title = f"Reward chest {letter or ''}".strip()
        beaten = [ambush for ambush in of("ambush") if letter and ambush.get("link") == letter and ambush["mobs"]]
        if not beaten:
            out.append(f"{title} has no ambush. Give an ambush the same letter.")
        elif all(ambush.get("after") for ambush in beaten):
            out.append(f"{title} only works with an ambush that starts when a player steps in.")
        elif letter in taken:
            out.append(f"Only one reward chest can have the letter {letter}.")
        taken.add(letter)
    for letter, last in walked_into(regions).items():
        if any(region["mobs"] and not region.get("after") and region.get("link") == letter and region is not last
               for region in of("ambush")) and any(region.get("link") == letter for region in of("gate", "reward")):
            out.append(f"Only one ambush can use the letter {letter}: the last one made. Give the others another letter, "
                       "or none.")
    shown = _shown(regions)
    if any(region.get("burst") and region["mobs"] and region is not shown for region in of("ambush")):
        out.append("An ambush's effect was left out. A map can show only one, and an objective comes first.")
    first = next(iter(_steps(list(_named(regions)))), None)
    if first and first[0][0]["kind"] == "ambush":
        out.append("An ambush is the first objective, so it starts with the map. Put a button or a fight before it.")
    return out


def _either(numbers):
    *most, last = map(str, numbers)
    return f"{', '.join(most)} or {last}" if most else last


def words(data):
    """The game's list of objective words with ours at its end. Every map adds the same ones, so maps never clash."""
    text = data.decode("utf-8-sig", "replace")
    have = {row[0].lower() for row in csv.reader(io.StringIO(text)) if row}
    out = io.StringIO()
    csv.writer(out, lineterminator="\r\n").writerows((k, v) for k, v in WORDS.items() if k not in have)
    return data + (b"" if data.endswith(b"\n") else b"\r\n") + out.getvalue().encode()


def needs_words(regions):
    return any(region["kind"] in SWITCHES for region in regions)


def _arena(region, name, group, pinned, shown):
    """An ambush as the game wants it. A wave comes once its time is up, or as soon as the one before it is beaten.
    Its gate has to be null when it has none: with anything else the game looks for a region called "gate" and leaves the
    whole ambush out when there isn't one."""
    count = sum(mob["count"] for mob in region["mobs"])
    waves = [{"count": count, "groups": [group], "spawn-at-region": f"*.*.{_mob_spot(name)}"} if pinned else [count, group]
             for _ in range(region.get("waves", 1))]
    return {"stretch": "*", "interval": region.get("pause", 1), "rest-interval": 0, "start-time": 1,
            "prespawn-mob": BURSTS[region["burst"]][1] if region.get("burst") and region is shown else "",
            "waves": waves, "gate": None, **({"is-boss": True} if region.get("boss") else {})}


def _closing(regions, letter, where, asset):
    """An ambush's gate: shut until it is beaten. A trap is open until it starts."""
    trap = any(region["kind"] == "gate" and region.get("link") == letter and region.get("trap") for region in regions)
    return {"object": asset, "start-unlocked": trap, "regions": where}


def level(document, regions, others=False):
    """The level with its mob groups and objectives: fights, switches and locked gates in the order made, then the end
    points. others: what crowded() says of its tile."""
    out = copy.deepcopy(document)
    out.setdefault("loctable-id", "creeperwoods")    # where the objective text above is looked up
    groups = out.setdefault("mob-groups", [])
    standing, objectives, finishes, ambushes = [], {}, [], []
    named = list(_named(regions))
    for region, name in named:
        if region["kind"] == "mobs":
            for mob in region["mobs"]:
                group = f"devkit-{mob['type']}"
                if group not in [g.get("id") for g in groups]:
                    groups.append({"id": group, "types": [{"type": mob["type"]}]})
                if group not in standing:
                    standing.append(group)
        elif region["kind"] == "fight" and region["mobs"]:
            group = f"devkit-{name}"
            groups.append({"id": group, "types": _groups(region)})
            objectives[name] = {"id": name, "name": TITLE, "description": FIGHT_TEXT, "displayMode": "MainObjective",
                                "killgroup": {"mobs": [sum(m["count"] for m in region["mobs"]), group],
                                              "reward": [1, "emerald"], "spawn-regions": [f"*.*.{name}"],
                                              "marker-region": f"*.*.{name}"}}
        elif region["kind"] == "ambush" and region["mobs"]:
            group = f"devkit-{name}"
            groups.append({"id": group, "types": _groups(region)})
            arena = _arena(region, name, group, _pinned(regions, others), _shown(regions))
            if region.get("after"):                 # the game's own "Survive the ambush" objectives name their stretch
                where = out["stretches"][0].setdefault("id", "devkit-map")
                objectives[name] = {"id": name, "name": TITLE, "description": FIGHT_TEXT, "displayMode": "MainObjective",
                                    "arena": {**arena, "stretch": where, "start-time": 2}}
            else:
                ambushes.append({"id": name, "trigger": f"*.*.{name}", "arena": arena})
        elif region["kind"] == "lock":
            color, letter = look_of(region)[3], region.get("link")
            keys = [f"*.*.{key}" for other, key in named if other["kind"] == "key" and other.get("link") == letter]
            objectives[name] = {"id": name, "name": TITLE, "description": KEY_TEXT[color], "displayMode": "MainObjective",
                                "click": {"object": look_of(region)[1], "count": 1, "locations": [f"*.*.{name}"],
                                          **({"key-locations": keys, "key-type": color} if keys else {})}}
        elif region["kind"] == "exitgate":
            finishes.append({"id": name, "name": TITLE, "description": FINISH_TEXT, "displayMode": "MainObjective",
                             "click": {"object": look_of(region)[1], "count": 1, "locations": [f"*.*.{name}"]}})
        elif region["kind"] == "finish":
            finishes.append({"id": name, "name": TITLE, "description": FINISH_TEXT, "displayMode": "MainObjective",
                             "gauntlet": {"end-region": f"*.*.{name}", "marker-region": f"*.*.{name}"}})
    if standing:
        out["default-mobs"] = {"only": standing, "density": 1}
    steps, opened = _steps(named), set()
    for step in reversed(steps):                    # a gate opens with the last objective that has its letter
        region, name = step[0]
        if region["kind"] in SWITCHES:
            _, asset, text = look_of(region)
            objectives[name] = {"id": name, "name": TITLE, "description": text + ("s" if len(step) > 1 else ""),
                                "displayMode": "MainObjective",
                                "click": {"object": asset, "count": len(step), "locations": [f"*.*.{n}" for _, n in step]}}
        letter = region.get("link")
        if region["kind"] == "lock" or not letter or letter in opened:
            continue
        opened.add(letter)
        where, asset = _gates(named, letter)
        if where and region["kind"] == "fight":
            objectives[name]["killgroup"]["gate"] = {"regions": where, "object": asset}
        elif where and region["kind"] == "ambush":
            objectives[name]["arena"]["gate"] = _closing(regions, letter, where, asset)
        elif where:
            objectives[name]["click"].update({"locked-doors": where, "door-path": asset})
    out["objectives"] = out.get("objectives", []) + [objectives[step[0][1]] for step in steps] + finishes
    entry = {}
    if any(region["kind"] in FIXED for region in regions):
        entry["rotations"] = [0]                    # the map is not turned, so what the game never turns fits
    if ambushes:
        letters = {region["link"]: challenge for (region, name) in named for challenge in ambushes
                   if challenge["id"] == name and region.get("link")}
        for letter, challenge in letters.items():
            where, asset = _gates(named, letter)
            if where and letter not in opened:
                challenge["arena"]["gate"] = _closing(regions, letter, where, asset)
        for region, name in named:
            if region["kind"] == "reward" and region.get("link") in letters:
                letters[region["link"]].setdefault("reward", {"region": f"*.*.{name}", "object": look_of(region)[1]})
        out["challenges"] = out.get("challenges", []) + ambushes
        entry["challenges"] = [challenge["id"] for challenge in ambushes]    # it only runs in a tile that lists it
    if entry:
        tiles = out.setdefault("tiles", [])
        for tile_id in [t for stretch in out.get("stretches", []) for t in stretch.get("tiles", [])]:
            mine = next((t for t in tiles if t.get("id") == tile_id), None)
            if mine is None:
                tiles.append(mine := {"id": tile_id})
            mine.update({**entry, "challenges": mine.get("challenges", []) + entry["challenges"]} if ambushes else entry)
    return out
