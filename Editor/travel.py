"""Where a tile's travel doors lead: the game teleports you there, so no map shows the two side by side.

A level file lists, for a tile, the doors that teleport: into named side dungeons, to a named place
("exit"), or, with neither, back to wherever this side dungeon was entered from.
"""


def _named(entry):
    return entry if isinstance(entry, str) else entry.get("id")


def destinations(game, level, tile_id):
    """{door or region name: [{"tile", "group", "where", "at"}]} for one tile of a level."""
    by_lower = {group.lower(): group for group in game.groups}
    tiles = {}                                              # tile id -> (group, tile)
    for used in level.get("object-groups", []):
        if group := by_lower.get(used.lower().removesuffix("/objectgroup")):
            for tile in game.read(game.groups[group])["objects"]:
                tiles.setdefault(tile["id"].lower(), (group, tile))
    grouped = {g["id"]: g.get("tiles", []) for g in level.get("tile-groups", [])}

    def listed(stretch):
        entries = list(stretch.get("tiles", []))
        for group in stretch.get("tile-groups", []):
            entries += grouped.get(group, [])
        names = (_named(e).split("@")[-1].lower() for e in entries)
        return [n for n in dict.fromkeys(names) if n in tiles]

    teleports = {}                                          # tile id -> its teleporting doors
    for rule in level.get("tiles", []):
        if rule.get("teleports"):
            teleports.setdefault(rule["id"].split("@")[-1].lower(), []).extend(rule["teleports"])
    dungeons = {d.get("id"): d.get("stretches", []) for d in level.get("dungeons", [])}

    def has(tile, name):
        return any((thing.get("name") or "").lower() == name for thing in tile.get("doors", []) + tile.get("regions", []))

    def found(teleport):
        """(tile id, what to call the place, the door or region you arrive at)."""
        arrive = (teleport.get("exit") or "").split(".")[-1].lower()
        if into := teleport.get("dungeons"):
            for dungeon in dict.fromkeys(map(_named, into)):
                if stretches := dungeons.get(dungeon):
                    for tile in listed(stretches[0])[:3]:
                        yield tile, dungeon, arrive or teleport["door"].lower()
        elif arrive:
            for tile, (_, entry) in tiles.items():
                if tile != tile_id.lower() and has(entry, arrive):
                    yield tile, "further on", arrive
        else:                                               # the way back
            here = {name for name, stretches in dungeons.items()
                    if any(tile_id.lower() in listed(s) for s in stretches)}
            for tile, doors in teleports.items():
                for door in doors:
                    if tile in tiles and here & set(map(_named, door.get("dungeons", []))):
                        yield tile, "back", door["door"].lower()

    out = {}
    for teleport in teleports.get(tile_id.lower(), []):
        seen = out.setdefault(teleport["door"], [])
        for tile, where, arrive in found(teleport):
            group, entry = tiles[tile]
            if all(one["tile"] != entry["id"] for one in seen):
                seen.append({"tile": entry["id"], "group": group, "where": where, "at": arrive})
        del seen[6:]                                        # a few choices are plenty
    return {name: choices for name, choices in out.items() if choices}
