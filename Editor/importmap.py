"""Bring a map made with the old tools (a .pak with its own level and tile files) into the Designer's file tree, so it
shows in the map list like a game map and can be opened and edited.

It copies the map's files into the extracted game data, never over a file that is already there, and writes a list of
what it copied so that it can be taken out again. Text files (Game.locres, .csv) are left alone, so a map can't change
the game's words here. A map that takes the place of one of the game's missions comes in under a name of its own beside
that mission (see stand_ins). A copy of the .pak is kept beside the list, to put the map in the game from (see game_files):
for playing on this PC only, it is someone else's map.
"""
import csv
import io
import json
import re
import shutil
import tempfile
import zipfile
from pathlib import Path

import myregions
from edits import parse_json
from unpack import read_index, read_data

LEVELS = "data/lovika/levels/"
PACKS = "data/resourcepacks/"
GROUPS = ("data/lovika/objectgroups/", "data/lovika/objectgroup/")
TAKE = (LEVELS, *GROUPS, "decor/", PACKS)
KINDS = (".json", ".umap", ".uasset", ".uexp", ".ubulk", ".png", ".tga")        # nothing else is needed to show a map
GAME_KINDS = (*KINDS, ".ufont", ".bnk", ".wem", ".uplugin")                       # what goes in the game with it
ABOUT = "data/designer/"                    # <level>.json: what a map built with the Designer says about itself
MOST = 2 << 30                              # bytes: no map is near this


def _inside(name):
    """The path of a file in the pak as a path under Content; None if it is not under one, or tries to get out."""
    parts = [part for part in name.replace("\\", "/").split("/") if part not in ("", ".")]
    at = next((i for i, part in enumerate(parts) if part.lower() == "content"), None)
    inside = parts[at + 1:] if at is not None else []
    if not inside or any(part == ".." or ":" in part or part != part.strip(" .") for part in inside):
        return None
    return "/".join(inside)


def plan(pak):
    """(files that could be taken: {path under Content: entry}, shape) for a pak."""
    entries, shape = read_index(pak, None)
    take = {}
    for name, entry in entries.items():
        inside = _inside(name)
        if inside and inside.lower().startswith(TAKE) and inside.lower().endswith(KINDS):
            take[inside] = entry
    return take, shape


def label_of(name):
    """What an import is called: the pak's own name, as a file name can have it."""
    return re.sub(r"[^\w-]+", "_", Path(str(name).replace("\\", "/")).stem).strip("_")[:60] or "map"


def imports(manifests):
    """What has been imported: {label: its list}."""
    found = {}
    for path in sorted(Path(manifests).glob("*.json")) if Path(manifests).is_dir() else []:
        try:
            saved = json.loads(path.read_text(encoding="utf-8"))
            numbers = saved.get("numbers") or {}
            found[path.stem] = {"from": str(saved.get("from", "")), "files": [str(f) for f in saved["files"]],
                                "numbers": {str(k): v for k, v in numbers.items() if isinstance(v, int)},
                                "renamed": {str(k): str(v) for k, v in (saved.get("renamed") or {}).items()}}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
    return found


def stems(files, folder):
    """The names, in small letters, of the .json files of one folder in a list of files."""
    return {f.lower()[len(folder):-5] for f in files if f.lower().startswith(folder) and f.lower().endswith(".json")}


def group_of(inside):
    """The name of the tile group a file is: "creeperwoods" for ".../objectgroups/creeperwoods/objectgroup.json"."""
    low = inside.lower()
    top = next((top for top in GROUPS if low.startswith(top)), None)
    return inside[len(top):-len("/objectgroup.json")] if top and low.endswith("/objectgroup.json") else None


def stand_ins(files, content, label, others=()):
    """Maps that take the place of one of the game's missions, as many were made: the game's own level file, changed to
    use tiles of the map's. They come in under names of their own, so the mission stays as it is.
    files: {path under Content: bytes} of the levels and tile groups in the pak. others: files that came with other imports, in
    small letters: a tile group among them gets a name of its own too, so that either map can be taken out again.
    -> {path in the pak: (path it gets, bytes)}. Empty when the levels use none of the map's own tiles: such a mod changes
    a mission's mobs or light, and there is no map in it."""
    content, fresh, swapped = Path(content), set(), {}
    for inside, data in files.items():
        if name := group_of(inside):
            if not (content / inside).exists():
                fresh.add(name.lower())
            elif inside.lower() in others or (content / inside).read_bytes() != data:
                swapped[name.lower()] = inside, f"{name}_{label}"
    found, used = [], set()
    for inside, data in files.items():
        if not inside.lower().startswith(LEVELS):
            continue
        try:
            level = parse_json(data.decode("utf-8-sig", "replace"))
            groups = [str(entry) for entry in level["object-groups"]]
        except (ValueError, KeyError, TypeError):
            continue
        plain = [group.lower().removesuffix("/objectgroup") for group in groups]
        if level.get("stretches") and any(name in fresh or name in swapped for name in plain):
            level["object-groups"] = [f"{swapped[name][1]}/objectgroup" if name in swapped else group for group, name in zip(groups, plain)]
            found.append((inside, level))
            used |= swapped.keys() & set(plain)
    out = {}
    for inside, level in found:
        name = label if len(found) == 1 else f"{Path(inside).stem}_{label}"
        if (content / LEVELS / f"{name}.json").exists():
            name += "_map"
        out[inside] = f"{LEVELS}{name}.json", json.dumps(level, separators=(",", ":")).encode()
    for name in used:
        inside, called = swapped[name]
        out[inside] = f"{inside[:-len(group_of(inside) + '/objectgroup.json')]}{called}/objectgroup.json", files[inside]
    return out


def extract(pak, content, label, manifests, called=None):
    """Copy the map's files into `content`. Returns {"made": [...], "kept": [...]}: files copied, and files left alone
    because the game or another import already has one. An earlier import of the same label is taken out first."""
    content, called = Path(content), called or Path(pak).name
    take, shape = plan(pak)
    if not any(p.lower().startswith(LEVELS) for p in take):
        raise ValueError(f"{called} has no map in it")
    if any(entry["locked"] for entry in take.values()):
        raise ValueError(f"{called} is locked with a key")
    if sum(entry["unpacked"] for entry in take.values()) > MOST:
        raise ValueError(f"{called} is too big")
    for name, entry in take.items():
        if entry["method"] not in (None, "zlib"):
            raise ValueError(f"{called} uses {entry['method']} compression, which can't be read")
    with open(pak, "rb") as file:               # all of it can be read, before anything is changed
        for entry in take.values():
            read_data(file, entry, shape, None)
    numbers = imports(manifests).get(label, {}).get("numbers", {})          # a map keeps the number it had
    before = remove(content, label, manifests, share=False)
    # a block picture pack is taken whole or not at all: parts of one would mix with the game's
    known = {name.lower()[len(PACKS):].split("/")[0] for name in take if name.lower().startswith(PACKS)}
    known = {pack for pack in known if (content / PACKS / pack / "blocks.json").is_file()}
    made, kept = [], []
    for inside in sorted(take):
        low = inside.lower()
        there = (content / inside).exists() or low.startswith(PACKS) and low[len(PACKS):].split("/")[0] in known
        (kept if there else made).append(inside)
    renamed = {}
    if not any(p.lower().startswith(LEVELS) for p in made):
        other = next((name for name, one in imports(manifests).items()
                      if stems(one["files"], LEVELS) & stems(kept, LEVELS)), None)
        if other:
            raise ValueError(f"this map is already imported as {other}")
        with open(pak, "rb") as file:
            renamed = stand_ins({inside: read_data(file, entry, shape, None) for inside, entry in take.items()
                                 if inside.lower().startswith((LEVELS, *GROUPS)) and inside.lower().endswith(".json")}, content, label,
                                {f.lower() for one in imports(manifests).values() for f in one["files"]})
        if not renamed:
            raise ValueError(f"{called} has no map of its own in it. It only changes the game's missions")
        kept = [inside for inside in kept if inside not in renamed]
    Path(manifests).mkdir(parents=True, exist_ok=True)
    # the list first, so that a copy cut short can be taken out too
    names = {inside: name for inside, (name, _) in renamed.items()}
    save(manifests, label, {"from": called, "files": made + sorted(names.values()), "numbers": numbers,
                            **({"renamed": names} if names else {})})
    try:
        shutil.copyfile(pak, Path(manifests) / f"{label}.pak")
        with open(pak, "rb") as file:
            for inside in made:
                data = read_data(file, take[inside], shape, None)
                target = content / inside
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
        for name, data in renamed.values():
            (content / name).parent.mkdir(parents=True, exist_ok=True)
            (content / name).write_bytes(data)
    except Exception:
        remove(content, label, manifests)
        raise
    return {"made": made + sorted(names.values()), "kept": kept, "again": bool(before)}


def save(manifests, label, one):
    (Path(manifests) / f"{label}.json").write_text(json.dumps(one, indent=1), encoding="utf-8")


def level_slug(stem):
    """The name an imported level is packed under in the game: nothing else there is called this."""
    return "imp_" + re.sub(r"[^a-z0-9]+", "_", stem.lower()).strip("_")


def title_of(stem):
    """What the map screen calls it: "SakuraGarden" is "Sakura Garden"."""
    return " ".join(re.sub(r"(?<=[a-z])(?=[A-Z])|[_\W]+", " ", stem).split()).title() or stem


def game_files(content, label, manifests):
    """What of an import's .pak goes in the game with it: {path under Content: bytes}. Left out: every file the game has
    one of, level files and texts (the caller makes those), and what an old map loader needed."""
    content, manifests = Path(content), Path(manifests)
    known = imports(manifests)
    brought, renamed = {f.lower() for f in known[label]["files"]}, known[label]["renamed"]
    others = {f.lower() for one in known.values() for f in one["files"]}        # those are no files of the game's either
    entries, shape = read_index(manifests / f"{label}.pak", None)
    packs, out = {}, {}
    with open(manifests / f"{label}.pak", "rb") as file:
        for name, entry in entries.items():
            inside = _inside(name)
            low = (inside or "").lower()
            if not inside or low.startswith((LEVELS, ABOUT, "bploader/", "localization/")) or not low.endswith(GAME_KINDS):
                continue
            if low.startswith(PACKS):
                pack = low[len(PACKS):].split("/")[0]
                if pack not in packs:                   # as when it was imported: all of a pack, or none of it
                    packs[pack] = any(f.startswith(f"{PACKS}{pack}/") for f in others)
                if not packs[pack]:
                    continue
            elif inside not in renamed and low not in others and (content / inside).exists():
                continue
            out[renamed.get(inside, inside)] = read_data(file, entry, shape, None)
    return out


def own_name(label, stem, manifests):
    """The name a map built with the Designer was given by whoever made it, or None."""
    entries, shape = read_index(Path(manifests) / f"{label}.pak", None)
    for name, entry in entries.items():
        if (_inside(name) or "").lower() == f"{ABOUT}{stem}.json".lower():
            with open(Path(manifests) / f"{label}.pak", "rb") as file:
                try:
                    called = parse_json(read_data(file, entry, shape, None).decode("utf-8", "replace")).get("name")
                    return " ".join(str(called or "").split())[:60] or None
                except (ValueError, AttributeError):
                    return None
    return None


def texts(content, label, manifests):
    """The words an import adds, for its objectives: ({table path: the game's table with the new lines at its end},
    {(table, key): text}). Lines the game's tables already have are left as the game has them."""
    content, manifests = Path(content), Path(manifests)
    entries, shape = read_index(manifests / f"{label}.pak", None)
    tables, words = {}, {}
    with open(manifests / f"{label}.pak", "rb") as file:
        for name, entry in entries.items():
            inside = _inside(name)
            if not inside or not re.fullmatch(r"decor/text/[^/]+\.csv", inside.lower()) or not (content / inside).is_file():
                continue
            ours = (content / inside).read_bytes()
            theirs = read_data(file, entry, shape, None).decode("utf-8-sig", "replace")
            rows = lambda text: {row[0]: row[1] for row in csv.reader(io.StringIO(text)) if len(row) > 1 and row[0]}
            have = {key.lower() for key in rows(ours.decode("utf-8-sig", "replace"))}
            new = {key: text for key, text in rows(theirs).items() if key.lower() not in have}
            if new:
                out = io.StringIO()
                csv.writer(out, lineterminator="\r\n").writerows(new.items())
                gap = b"" if ours.endswith(b"\n") else b"\r\n"
                tables[inside] = ours + gap + out.getvalue().encode("utf-8")
                if inside.lower() == myregions.TABLE.lower():       # maps made here add these to it, so all of them do
                    tables[inside] = myregions.words(tables[inside])
                words.update({(Path(inside).stem, key): text for key, text in new.items()})
    return tables, words


def bring(file, called, content, manifests):
    """Import a .pak, or every .pak with a map in a .zip, as it was downloaded.
    Returns ([{"label", "from", "made", "kept", "again"}], [what went wrong])."""
    with open(file, "rb") as opened:
        start = opened.read(4)
    if start != b"PK\3\4":
        if start == b"Rar!" or start == b"7z\xbc\xaf":
            raise ValueError(f"{called} needs unpacking first. Then choose the .pak inside")
        return [_bring_pak(file, called, content, manifests)], []
    done, problems = [], []
    with zipfile.ZipFile(file) as archive, tempfile.TemporaryDirectory() as temp:
        paks = [info for info in archive.infolist() if info.filename.lower().endswith(".pak")]
        if not paks:
            raise ValueError(f"{called} has no .pak in it")
        if sum(info.file_size for info in paks) > MOST:
            raise ValueError(f"{called} is too big")
        for info in paks:
            name, loose = re.split(r"[/\\]", info.filename)[-1], Path(temp) / "map.pak"
            with archive.open(info) as packed, open(loose, "wb") as out:
                while chunk := packed.read(1 << 20):
                    out.write(chunk)
            try:
                done.append(_bring_pak(loose, name, content, manifests))
            except ValueError as error:
                problems.append(str(error))
    return done, problems


def _bring_pak(pak, called, content, manifests):
    """One pak: over an earlier import of the same map, or under a label nothing else has."""
    try:
        levels = stems(plan(pak)[0], LEVELS)
    except ValueError as error:
        raise ValueError(str(error).replace(Path(pak).name, called)) from None
    here = imports(manifests)
    label = next((name for name, one in here.items() if levels & stems(one["files"], LEVELS)
                  or one["from"] == called and levels & stems(one["renamed"], LEVELS)), None)
    if not label:
        label, number = label_of(called), 2
        while label.lower() in {name.lower() for name in here}:
            label, number = f"{label_of(called)}_{number}", number + 1
    return {"label": label, "from": called, **extract(pak, content, label, manifests, called)}


def share_out(content, label, manifests):
    """Hand the files another import needs too over to it, as its own .pak has them, before this one is taken out."""
    known = imports(manifests)
    mine = {f.lower(): f for f in known[label]["files"]} if label in known else {}
    for name in sorted(known.keys() - {label}):
        given = {}
        try:
            take, shape = plan(Path(manifests) / f"{name}.pak")
            with open(Path(manifests) / f"{name}.pak", "rb") as file:
                for inside, entry in take.items():
                    if inside.lower() in mine and inside not in known[name]["renamed"]:
                        given[mine[inside.lower()]] = read_data(file, entry, shape, None)
        except (OSError, ValueError):                           # its .pak can't be read: nothing to hand over
            continue
        for inside, data in given.items():
            (Path(content) / inside).write_bytes(data)
            del mine[inside.lower()]
        for one, change in ((name, lambda files: files + sorted(given)), (label, lambda files: [f for f in files if f not in given])):
            path = Path(manifests) / f"{one}.json"
            saved = json.loads(path.read_text(encoding="utf-8"))
            save(manifests, one, {**saved, "files": change(saved["files"])})


def remove(content, label, manifests, share=True):
    """Take out the files an import copied, and the folders that leaves empty. What another import needs stays for it,
    unless share is off (this one is about to be imported again)."""
    content, path = Path(content), Path(manifests) / f"{label}.json"
    if not path.is_file():
        return []
    if share:
        share_out(content, label, manifests)
    gone, folders = [], set()
    for inside in json.loads(path.read_text(encoding="utf-8"))["files"]:
        if _inside("Content/" + inside) != inside:              # a list that was tampered with
            continue
        target = content / inside
        if target.is_file():
            target.unlink()
            gone.append(inside)
            folders.add(target.parent)
    for folder in sorted(folders, key=lambda f: -len(f.parts)):
        while folder != content and content in folder.parents:
            try:
                folder.rmdir()                                  # refuses a folder with anything in it
            except OSError:
                break
            folder = folder.parent
    path.unlink()
    path.with_suffix(".pak").unlink(missing_ok=True)            # our copy; the one that was downloaded stays
    return gone


if __name__ == "__main__":
    # a self-check with a made-up pak, laid out as the old tools make them (version 3, nothing packed)
    import hashlib
    import struct
    from unpack import MAGIC

    def string(value):
        return struct.pack("<i", len(value) + 1) + value.encode() + b"\0"

    def make(path, files):
        body, records = bytearray(), []
        for name, data in files.items():
            def record(offset):
                return struct.pack("<qqqI20sBI", offset, len(data), len(data), 0, b"\0" * 20, 0, 0)
            records.append(string(name) + record(len(body)))
            body += record(0) + data
        index = string("../../../Dungeons/") + struct.pack("<I", len(records)) + b"".join(records)
        path.write_bytes(bytes(body) + index + struct.pack("<IIQQ20s", MAGIC, 3, len(body), len(index),
                                                           hashlib.sha1(index).digest()))

    with tempfile.TemporaryDirectory() as temp:
        root, lists = Path(temp) / "game" / "Content", Path(temp) / "lists"
        (root / "data/lovika/levels").mkdir(parents=True)
        (root / "data/lovika/levels/squidcoast.json").write_bytes(b"the game's")
        (root / "data/resourcepacks/desert").mkdir(parents=True)
        (root / "data/resourcepacks/desert/blocks.json").write_bytes(b"the game's")
        pak = Path(temp) / "My Map!.pak"
        make(pak, {"Content/data/lovika/levels/hall.json": b"{}", "Content/data/lovika/levels/squidcoast.json": b"changed",
                   "Content/Decor/Maps/Hall/x.umap": b"map", "Content/Localization/Game/en/Game.locres": b"words",
                   "Content/Decor/../../../../out.json": b"sly", "Content/Decor/run.exe": b"sly",
                   "Content/data/resourcepacks/new/blocks.json": b"{}",
                   "Content/data/resourcepacks/desert/images/a.png": b"mixed"})
        assert label_of("C:\\x\\My Map!.pak") == "My_Map"
        for again in (False, True):
            done = extract(pak, root, "My_Map", lists)
            assert done["made"] == ["Decor/Maps/Hall/x.umap", "data/lovika/levels/hall.json", "data/resourcepacks/new/blocks.json"]
            assert len(done["kept"]) == 2 and done["again"] == again
        assert (root / "data/lovika/levels/squidcoast.json").read_bytes() == b"the game's"
        assert sorted(game_files(root, "My_Map", lists)) == ["Decor/Maps/Hall/x.umap", "data/resourcepacks/new/blocks.json"]
        save(lists, "My_Map", {**imports(lists)["My_Map"], "numbers": {"hall": 203}})
        extract(pak, root, "My_Map", lists)
        assert imports(lists)["My_Map"]["numbers"] == {"hall": 203}         # imported again: the same number
        assert title_of("SakuraGarden") == "Sakura Garden" and title_of("great_hall") == "Great Hall"
        worded, table = Path(temp) / "w.pak", "Decor/Text/hallLabels.csv"
        (root / "Decor/Text").mkdir(parents=True)
        (root / table).write_bytes(b"Key,SourceString\r\nold,The game's")
        make(worded, {f"Content/{table}": b'Key,SourceString\r\nold,Changed\r\nnew,"Go, now"\r\n',
                      "Content/data/lovika/levels/w.json": b"{}"})
        extract(worded, root, "w", lists)
        tables, words = texts(root, "w", lists)
        assert tables == {table: b'Key,SourceString\r\nold,The game\'s\r\nnew,"Go, now"\r\n'}, tables
        assert words == {("hallLabels", "new"): "Go, now"}
        remove(root, "w", lists)
        shutil.rmtree(root / "Decor/Text")
        assert not list(Path(temp).rglob("out.json")) and not list(Path(temp).rglob("*.exe"))
        try:
            extract(pak, root, "other", lists)
        except ValueError as error:
            assert "imported as My_Map" in str(error)
        else:
            raise AssertionError("the same map went in twice")
        other = Path(temp) / "other" / "My Map!.pak"            # another map in a pak of the same name
        other.parent.mkdir()
        make(other, {"Content/data/lovika/levels/yard.json": b"{}"})
        packed = Path(temp) / "both.zip"
        with zipfile.ZipFile(packed, "w") as archive:
            archive.write(pak, "a/My Map!.pak")
            archive.write(other, "b/My Map!.pak")
            archive.writestr("c/broken.pak", b"nothing")
        done, problems = bring(packed, "both.zip", root, lists)
        assert [(d["label"], d["again"]) for d in done] == [("My_Map", True), ("My_Map_2", False)], done
        assert problems == ["broken.pak is not a pak that can be read"], problems
        # a map in the place of a mission: one with tiles of its own, one that changes the game's
        (root / "data/lovika/objectgroups/coast").mkdir(parents=True)
        (root / "data/lovika/objectgroups/coast/objectgroup.json").write_bytes(b'{"objects":[]}')
        stands = Path(temp) / "Castle.pak"
        make(stands, {"Content/data/lovika/levels/squidcoast.json":
                      b'{"id":"SquidCoast","object-groups":["Coast/objectgroup","castle/objectgroup"],"stretches":[1,],}',
                      "Content/data/lovika/objectgroups/Coast/objectgroup.json": b'{"objects":[1]}',
                      "Content/data/lovika/objectgroups/castle/objectgroup.json": b'{"objects":[2]}'})
        for again in (False, True):
            done, _ = bring(stands, "Castle.pak", root, lists)
            assert (done[0]["label"], done[0]["again"], done[0]["kept"]) == ("Castle", again, []), done
        level = json.loads((root / "data/lovika/levels/Castle.json").read_bytes())
        assert level["object-groups"] == ["Coast_Castle/objectgroup", "castle/objectgroup"] and level["id"] == "SquidCoast"
        assert {p: d for p, d in game_files(root, "Castle", lists).items()} == {
            "data/lovika/objectgroups/Coast_Castle/objectgroup.json": b'{"objects":[1]}',
            "data/lovika/objectgroups/castle/objectgroup.json": b'{"objects":[2]}'}
        assert (root / "data/lovika/levels/squidcoast.json").read_bytes() == b"the game's"
        assert len(remove(root, "Castle", lists)) == 3
        assert (root / "data/lovika/objectgroups/coast/objectgroup.json").read_bytes() == b'{"objects":[]}'
        # a second map with the same tiles: its own copy of them, and either can go without hurting the other
        bring(stands, "Castle.pak", root, lists)
        again = Path(temp) / "Castle two.pak"
        make(again, {"Content/data/lovika/levels/creek.json": b'{"object-groups":["castle/objectgroup"],"stretches":[1]}',
                     "Content/data/lovika/objectgroups/castle/objectgroup.json": b'{"objects":[2]}'})
        (root / "data/lovika/levels/creek.json").write_bytes(b"the game's")
        bring(again, "Castle two.pak", root, lists)
        assert json.loads((root / "data/lovika/levels/Castle_two.json").read_bytes())["object-groups"] == ["castle_Castle_two/objectgroup"]
        third = Path(temp) / "Third.pak"
        make(third, {"Content/data/lovika/levels/third.json": b"{}",
                     "Content/data/lovika/objectgroups/castle/objectgroup.json": b'{"objects":[3]}'})
        assert bring(third, "Third.pak", root, lists)[0][0]["kept"] == ["data/lovika/objectgroups/castle/objectgroup.json"]
        remove(root, "Castle", lists)
        assert (root / "data/lovika/objectgroups/castle/objectgroup.json").read_bytes() == b'{"objects":[3]}'
        assert (root / "data/lovika/objectgroups/castle_Castle_two/objectgroup.json").is_file()
        assert len(remove(root, "Third", lists)) == 2 and len(remove(root, "Castle_two", lists)) == 2
        (root / "data/lovika/levels/creek.json").unlink()
        tweak = Path(temp) / "Tweak.pak"                                # no tiles of its own: not a map
        make(tweak, {"Content/data/lovika/levels/squidcoast.json": b'{"object-groups":["coast/objectgroup"],"stretches":[1]}'})
        try:
            bring(tweak, "Tweak.pak", root, lists)
        except ValueError as error:
            assert "no map of its own" in str(error)
        else:
            raise AssertionError("a mod without a map was imported")
        shutil.rmtree(root / "data/lovika/objectgroups")
        assert remove(root, "My_Map_2", lists) == ["data/lovika/levels/yard.json"]
        assert len(remove(root, "My_Map", lists)) == 3 and not imports(lists) and not list(lists.iterdir())
        assert sorted(p.name for p in root.rglob("*")) == ["blocks.json", "data", "desert", "levels", "lovika", "resourcepacks", "squidcoast.json"]
    print("ok")
