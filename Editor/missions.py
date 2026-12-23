"""A mission as a whole: its sections in order, the maps each may use, and which mobs each sends.

A change is kept in the project as {"only": [...], "density": number or None}. An entry of "only" is a mob group
of the level file by its id, or "mob:<type>" for a single kind.

Arenas and objective fights name their own mobs, as [count, name] per wave. A changed fight is kept whole. A few
waves are written another way (bosses with several groups): those are shown and kept as they are.
"""
import copy

import edits
import placed

SKIPPED = {"lobby", "menudummy"}


def names(game):
    return sorted((p.stem for p in (game.lovika / "levels").glob("*.json") if p.stem.lower() not in SKIPPED),
                  key=str.lower)


def path(game, name):
    name = name.partition("#")[0]                           # "mission#area" is a side area of the mission
    if name not in names(game):
        raise ValueError(f"no mission called {name}")
    return game.lovika / "levels" / f"{name}.json"


def mob_types(game):
    """Every kind of mob any level file asks for."""
    if not getattr(game, "all_mobs", None):
        found = set()
        for name in names(game):
            if game.imported(path(game, name)):             # it may ask for mobs the game does not have
                continue
            try:
                for group in game.read(path(game, name)).get("mob-groups", []):
                    found.update(t["type"] for t in group.get("types", []) if t.get("type") and t.get("max") != 0)
            except Exception:
                pass        # already reported when the maps were listed
        game.all_mobs = sorted(found, key=lambda name: (name.lower(), name))     # some are written two ways: always the same one
    return game.all_mobs


def sections(level):
    """(key, label, section) in the order the level lists them: the way through, then the side dungeons."""
    for i, stretch in enumerate(level.get("stretches", [])):
        yield f"main/{i}", stretch.get("id") or f"section {i + 1}", stretch
    for dungeon in level.get("dungeons", []):
        for i, stretch in enumerate(dungeon.get("stretches", [])):
            yield (f"{dungeon.get('id')}/{i}",
                   f"side: {dungeon.get('id')}" + (f" {i + 1}" if len(dungeon["stretches"]) > 1 else ""), stretch)


def _pair(value):
    return (isinstance(value, list) and len(value) == 2 and isinstance(value[0], int)
            and isinstance(value[1], str))


def fights(level):
    """(key, label, holder, field): every arena's waves and every objective's or challenge's own mobs."""
    def walk(value, path, label):
        if isinstance(value, dict):
            for field, inner in value.items():
                if field == "waves" and isinstance(inner, list) and inner:
                    yield f"wave:{path}/waves", f"{label} (arena)", value, field
                elif field == "mobs" and _pair(inner):
                    yield f"wave:{path}/mobs", label, value, field
                else:
                    yield from walk(inner, f"{path}/{field}", label)
        elif isinstance(value, list):
            for i, inner in enumerate(value):
                yield from walk(inner, f"{path}/{i}", label)

    for top in ("objectives", "challenges"):
        for i, item in enumerate(level.get(top, [])):
            if top == "objectives":
                label = f"objective {i + 1}: " + str(item.get("description", "")).strip("_").removeprefix("description_").strip("_").replace("_", " ")
            else:
                label = f"challenge: {item.get('id', i + 1)}"
            yield from walk(item, f"{top}/{i}", label)


def clean_waves(choice):
    out = []
    for wave in (choice or [])[:40]:
        if isinstance(wave, dict):
            out.append(wave)
        elif wave and wave[1]:
            out.append([min(50, max(1, int(wave[0]))), str(wave[1])])
    return out or None


def _mobs(value):
    if not value:
        return None
    only = [e if isinstance(e, str) else e.get("id") for e in value.get("only", []) + value.get("add", [])]
    return {"only": only, "density": value.get("density")}


def view(game, name, saved):
    level = game.read(path(game, name))
    groups = {g.get("id"): [t.get("type") for t in g.get("types", []) if t.get("max") != 0]
              for g in level.get("mob-groups", [])}
    maps = {}                                   # tile id -> the group whose pieces hold it
    by_lower = {g.lower(): g for g in game.groups}
    for used in level.get("object-groups", []):
        group = by_lower.get(used.lower().removesuffix("/objectgroup"))
        if group:
            for tile in game.read(game.groups[group])["objects"]:
                maps.setdefault(tile["id"], group)
    tile_groups = {g.get("id"): g.get("tiles", []) for g in level.get("tile-groups", [])}
    parts = []
    for key, label, stretch in sections(level):
        wanted = list(stretch.get("tiles", []))
        for group in stretch.get("tile-groups", []):
            wanted += tile_groups.get(group if isinstance(group, str) else group.get("id"), [])
        ids = dict.fromkeys(t if isinstance(t, str) else t.get("id") for t in wanted)
        parts.append({"key": key, "label": label, "game": _mobs(stretch.get("mobs")),
                      "chosen": saved.get("parts", {}).get(key),
                      "tiles": [{"id": t, "group": maps[t]} for t in ids if t in maps]})
    return {"name": name, "default": {"game": _mobs(level.get("default-mobs")), "chosen": saved.get("default")},
            "parts": parts, "groups": groups, "types": mob_types(game),
            "fights": [{"key": key, "label": label, "waves": field == "waves",
                        "game": holder[field] if field == "waves" else [holder[field]],
                        "chosen": saved.get("waves", {}).get(key)}
                       for key, label, holder, field in fights(level)]}


def clean(choice):
    only = [str(e) for e in (choice or {}).get("only", []) if e][:40]
    if not only:
        return None
    density = choice.get("density")
    return {"only": only, "density": None if density in (None, "") else min(10.0, max(0.0, float(density)))}


def apply(level, saved):
    """The level file with the project's mobs in it."""
    level = copy.deepcopy(level)
    groups = level.setdefault("mob-groups", [])
    have = {g.get("id") for g in groups}

    def named(entry):
        if not entry.startswith("mob:"):
            return entry
        kind = entry[4:]                        # a single kind is asked for through a group of its own
        wrapped = f"devkit-{kind}"
        if wrapped not in have:
            groups.append({"id": wrapped, "types": [{"type": kind}]})
            have.add(wrapped)
        return wrapped

    def mobs(choice, before):
        only = [named(entry) for entry in choice["only"]]
        out = {k: v for k, v in (before or {}).items() if k not in ("only", "add", "not")}
        out["only"] = only
        if choice.get("density") is not None:
            out["density"] = choice["density"]
        return out

    if saved.get("default"):
        level["default-mobs"] = mobs(saved["default"], level.get("default-mobs"))
    for key, _, stretch in sections(level):
        if key in saved.get("parts", {}):
            stretch["mobs"] = mobs(saved["parts"][key], stretch.get("mobs"))
    for key, _, holder, field in list(fights(level)):
        chosen = saved.get("waves", {}).get(key)
        if chosen:
            waves = [w if isinstance(w, dict) else [w[0], named(w[1])] for w in chosen]
            holder[field] = waves if field == "waves" else waves[0]
    for key, _, holder in rewards(level):
        if saved.get("rewards", {}).get(key):
            holder["object"] = saved["rewards"][key]
    return level


# ---- what can be set at one place in one map -------------------------------
CHEST_CHOICES = (("Decor/Prefabs/RewardChest/BP_WoodenChest_Reward", "wooden chest"),
                 ("Decor/Prefabs/RewardChest/BP_FancyChest_Reward", "fancy chest"),
                 ("Decor/Prefabs/RewardChest/BP_EmeraldChest_Reward", "emerald chest (untried)"),
                 ("Decor/Prefabs/RewardChest/BP_DeluxeChest", "diamond / obsidian chest (untried)"))


def rewards(level):
    """(key, label, holder) for every reward chest the level puts on a marked spot."""
    def walk(value, path, label):
        if isinstance(value, dict):
            if isinstance(value.get("region"), str) and "chest" in str(value.get("object", "")).lower():
                yield f"reward:{path}", label, value
            for field, inner in value.items():
                yield from walk(inner, f"{path}/{field}", label)
        elif isinstance(value, list):
            for i, inner in enumerate(value):
                yield from walk(inner, f"{path}/{i}", label)

    for top in ("objectives", "challenges"):
        for i, item in enumerate(level.get(top, [])):
            yield from walk(item, f"{top}/{i}", str(item.get("id") or f"objective {i + 1}"))


def _patterns(value):
    """Every "stretch.tile.name" spot an objective or challenge mentions."""
    if isinstance(value, dict):
        for inner in value.values():
            yield from _patterns(inner)
    elif isinstance(value, list):
        for inner in value:
            yield from _patterns(inner)
    elif isinstance(value, str) and "." in value and "/" not in value:
        yield value


def _touches(level, key, tile_id, name):
    top, number = key.split(":", 1)[1].split("/")[:2]
    return bool(name) and any(placed._matches(p, tile_id, name) for p in _patterns(level[top][int(number)]))


def spot_allowed(game, level, tile_id, region):
    """A spawn spot can be given one kind of mob, the way the game does it: named after it and tagged "fixed".

    Not one an arena uses, and not one the level calls by its name, which renaming would break.
    """
    name, tags = region.get("name") or "", (region.get("tags") or "").lower()
    if region.get("type") != "spawn" or "arena" in tags:
        return False
    if name and name.lower() not in {t.lower() for t in mob_types(game)}:
        return False
    return not (name and any(placed._matches(p, tile_id, name)
                             for p in _patterns([level.get("objectives"), level.get("challenges")])))


def here(game, level_name, tile_id, tile, spots, saved, number):
    """What can be set in this map, or, given a marked area's number, at that place only."""
    level = game.read(path(game, level_name))
    whole = view(game, level_name, saved)
    out = {"mission": level_name, "groups": whole["groups"], "types": whole["types"], "sections": [],
           "usual": None, "fights": [], "rewards": [], "spot": None, "note": None}
    regions = tile.get("regions", [])
    names = [r.get("name") or r.get("tags") or "" for r in regions]
    if number is None:
        out["sections"] = [p for p in whole["parts"] if any(t["id"] == tile_id for t in p["tiles"])]
        out["usual"] = whole["default"]
        out["fights"] = [f for f in whole["fights"]
                         if any(_touches(level, f["key"], tile_id, name) for name in names)]
        for part in out["sections"]:
            part["tiles"] = []
        return out
    region, name = regions[number], names[number]
    arena = region.get("type") == "spawn" and "arena" in (region.get("tags") or "").lower()
    out["fights"] = [f for f in whole["fights"]
                     if _touches(level, f["key"], tile_id, name)
                     or arena and f["waves"] and any(_touches(level, f["key"], tile_id, n) for n in names)]
    chosen = saved.get("rewards", {})
    out["rewards"] = [{"key": key, "label": label, "game": holder["object"], "chosen": chosen.get(key),
                       "choices": CHEST_CHOICES}
                      for key, label, holder in rewards(level)
                      if placed._matches(holder["region"], tile_id, name or "?")]
    if spot_allowed(game, level, tile_id, region):
        out["spot"] = {"key": f"spot:{number}", "game": region.get("name") or None,
                       "chosen": spots.get(str(number), {}).get("mob"),
                       "count": spots.get(str(number), {}).get("count", 1), "wide": edits.wide(region)}
    elif region.get("type") == "loot" and not out["rewards"]:
        out["note"] = "The game decides whether a chest appears here, and which kind. You can move the spot."
    return out
