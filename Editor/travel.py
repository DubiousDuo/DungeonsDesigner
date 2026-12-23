"""Where a tile's travel doors lead: the game teleports you there, so no map shows the two side by side.

A level file lists, for a tile, the doors that teleport: into named side dungeons, to a named place
("exit"), or, with neither, back the way you came. The way back and the doors you only arrive at are
worked out from the links that lead to them.
"""


def _named(entry):
    return entry if isinstance(entry, str) else entry.get("id") or ""


def _tile(name):
    return _named(name).split("@")[-1].lower()


def _links(game, level):
    """One level: (tiles, {tile: teleporting doors}, {dungeon: tiles}, [(from, door, to, where, at)])."""
    by_lower = {group.lower(): group for group in game.groups}
    tiles = {}                                              # tile id -> (group, tile)
    for used in level.get("object-groups", []):
        if group := by_lower.get(used.lower().removesuffix("/objectgroup")):
            for tile in game.read(game.groups[group])["objects"]:
                tiles.setdefault(tile["id"].lower(), (group, tile))
    grouped = {g["id"]: g.get("tiles", []) for g in level.get("tile-groups", [])}

    def mentioned(value):
        """Every tile a stretch can bring in, however deep: its own, its groups', side paths and dead ends."""
        if isinstance(value, str):
            if _tile(value) in tiles:
                yield _tile(value)
            for entry in grouped.get(value, []):
                if _tile(entry) in tiles:
                    yield _tile(entry)
        elif isinstance(value, list):
            for one in value:
                yield from mentioned(one)
        elif isinstance(value, dict):
            for key, one in value.items():
                if key not in ("mobs", "prop-groups"):
                    yield from mentioned(one)

    teleports = {}
    for rule in level.get("tiles", []):
        for door in rule.get("teleports") or []:
            teleports.setdefault(_tile(rule), []).append(door)
    dungeons = {d.get("id"): list(dict.fromkeys(mentioned(d.get("stretches", [])))) for d in level.get("dungeons", [])}

    entries = {d.get("id"): [list(mentioned(s)) for s in d.get("stretches", [])] for d in level.get("dungeons", [])}

    places = {}                                             # door or region name -> tiles that have it
    for tile_id, (_, tile) in tiles.items():
        for thing in tile.get("doors", []) + tile.get("regions", []):
            if name := (thing.get("name") or "").lower():
                places.setdefault(name, []).append(tile_id)

    links = []
    for source, doors in teleports.items():
        for teleport in doors:
            door, path = teleport.get("door") or "", (teleport.get("exit") or "").lower().split(".")
            arrive = path[-1]
            if into := teleport.get("dungeons"):
                for dungeon in dict.fromkeys(map(_named, into)):
                    inside, wanted = dungeons.get(dungeon, []), places.get(arrive or door.lower(), [])
                    marked = []
                    for stretch in entries.get(dungeon, []):        # you come in at the first part that has the door
                        if marked := [t for t in stretch if t in wanted]:
                            break
                    for target in (marked or inside[:3]):
                        links.append((source, door, target, dungeon, arrive or door.lower()))
            elif arrive:
                named = [t for t in places.get(arrive, []) if t != source]
                middle = path[-2] if len(path) > 1 else ""
                for target in ([middle] if middle in tiles else named):
                    links.append((source, door, target, "further on", arrive))
    return tiles, teleports, dungeons, links


def destinations(game, levels, tile_id):
    """{door or region name: [{"tile", "group", "where", "at"}]} for one tile.

    levels: (name, document) of the level files that use its map, the likeliest first. A teleporting door with nowhere to
    show is listed with no places.
    """
    here, out = tile_id.lower(), {}

    def add(door, tiles, target, where, at, area=None):
        seen = out.setdefault(door, [])
        if target in tiles and target != here:
            group, entry = tiles[target]
            names = [(t.get("name") or "").lower() for t in entry.get("doors", []) + entry.get("regions", [])]
            if at not in names:                             # nothing of that name there: by its first door
                at = next((n for n in names if n), at)
            if len(seen) < 6 and all(one["tile"] != entry["id"] for one in seen):
                seen.append({"tile": entry["id"], "group": group, "where": where, "at": at, "map": area})

    for name, level in levels:
        long = {d.get("id") for d in level.get("dungeons", []) if len(d.get("stretches", [])) > 1}
        known = game.__dict__.setdefault("travel_links", {})      # the game's own levels stay as they are
        if name in game.mine or id(level) not in known:
            known[id(level)] = (level, _links(game, level))
        tiles, teleports, dungeons, links = known[id(level)][1]
        if here not in tiles:
            continue
        mine = [t.get("door") or "" for t in teleports.get(here, [])]
        if any(dungeons[name] == [here] for name in dungeons):      # a one-room side area: the game brings
            sources = {link[0] for link in links if link[2] == here}  # you back out by itself, so its doors do
            if not any(source in sources for source, door, target, _, _ in links if source == here):
                mine += [name for d in tiles[here][1].get("doors", [])
                         if (name := d.get("name") or "") and name not in mine]
        for source, door, target, where, at in links:
            if source == here:
                add(door, tiles, target, where, at, f"{name}#{where}" if where in long else None)
        arriving = [link for link in links if link[2] == here]
        inside = {name for name, members in dungeons.items() if here in members}
        for source, door, _, _, at in arriving:            # a door you arrive at leads back
            own = {(t.get("name") or "").lower() for t in tiles[here][1].get("doors", [])}
            if at in own and not out.get(at):
                add(at, tiles, source, "back", door.lower())
        for door in mine:
            if out.get(door):
                continue
            out.setdefault(door, [])
            for source, way, _, _, _ in arriving:
                add(door, tiles, source, "back", way.lower())
            for source, way, target, _, _ in links:        # into the side area this tile is in
                if target in {t for name in inside for t in dungeons[name]}:
                    add(door, tiles, source, "back", way.lower())
            for _, way, target, _, _ in links:             # the same door at the far end
                if way == door:
                    add(door, tiles, target, "the other end", door.lower())
            for source, doors in teleports.items():
                if any((t.get("door") or "") == door for t in doors):
                    add(door, tiles, source, "the other end", door.lower())
    return out
