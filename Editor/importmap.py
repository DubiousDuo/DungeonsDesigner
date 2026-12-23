"""Bring a map made with the old tools (a .pak with its own level and tile files) into the Designer's file tree, so it
shows in the map list like a game map and can be opened and edited.

It copies the map's files into the extracted game data, never over a file that is already there, and writes a list of
what it copied so that it can be taken out again. Text files (Game.locres, .csv) are left alone, so a map can't change
the game's words here. A copy of the .pak is kept beside the list, to put the map in the game from (see game_files):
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
from unpack import read_index, read_data

LEVELS = "data/lovika/levels/"
PACKS = "data/resourcepacks/"
TAKE = (LEVELS, "data/lovika/objectgroups/", "data/lovika/objectgroup/", "decor/", PACKS)
KINDS = (".json", ".umap", ".uasset", ".uexp", ".ubulk", ".png", ".tga")        # nothing else is needed to show a map
GAME_KINDS = (*KINDS, ".ufont", ".bnk", ".wem", ".uplugin")                       # what goes in the game with it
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
                                "numbers": {str(k): v for k, v in numbers.items() if isinstance(v, int)}}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
    return found


def stems(files, folder):
    """The names, in small letters, of the .json files of one folder in a list of files."""
    return {f.lower()[len(folder):-5] for f in files if f.lower().startswith(folder) and f.lower().endswith(".json")}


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
    before = remove(content, label, manifests)
    # a block picture pack is taken whole or not at all: parts of one would mix with the game's
    known = {name.lower()[len(PACKS):].split("/")[0] for name in take if name.lower().startswith(PACKS)}
    known = {pack for pack in known if (content / PACKS / pack / "blocks.json").is_file()}
    made, kept = [], []
    for inside in sorted(take):
        low = inside.lower()
        there = (content / inside).exists() or low.startswith(PACKS) and low[len(PACKS):].split("/")[0] in known
        (kept if there else made).append(inside)
    if not any(p.lower().startswith(LEVELS) for p in made):
        other = next((name for name, one in imports(manifests).items()
                      if stems(one["files"], LEVELS) & stems(kept, LEVELS)), None)
        raise ValueError(f"this map is already imported as {other}" if other else
                         f"{called} only changes the game's own maps, which can't be imported")
    Path(manifests).mkdir(parents=True, exist_ok=True)
    # the list first, so that a copy cut short can be taken out too
    save(manifests, label, {"from": called, "files": made, "numbers": numbers})
    try:
        shutil.copyfile(pak, Path(manifests) / f"{label}.pak")
        with open(pak, "rb") as file:
            for inside in made:
                data = read_data(file, take[inside], shape, None)
                target = content / inside
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
    except Exception:
        remove(content, label, manifests)
        raise
    return {"made": made, "kept": kept, "again": bool(before)}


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
    brought = {f.lower() for f in imports(manifests)[label]["files"]}
    entries, shape = read_index(manifests / f"{label}.pak", None)
    packs, out = {}, {}
    with open(manifests / f"{label}.pak", "rb") as file:
        for name, entry in entries.items():
            inside = _inside(name)
            low = (inside or "").lower()
            if not inside or low.startswith((LEVELS, "bploader/", "localization/")) or not low.endswith(GAME_KINDS):
                continue
            if low.startswith(PACKS):
                pack = low[len(PACKS):].split("/")[0]
                if pack not in packs:                   # as when it was imported: all of a pack, or none of it
                    packs[pack] = any(f.startswith(f"{PACKS}{pack}/") for f in brought)
                if not packs[pack]:
                    continue
            elif low not in brought and (content / inside).exists():
                continue
            out[inside] = read_data(file, entry, shape, None)
    return out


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
    label = next((name for name, one in here.items() if levels & stems(one["files"], LEVELS)), None)
    if not label:
        label, number = label_of(called), 2
        while label.lower() in {name.lower() for name in here}:
            label, number = f"{label_of(called)}_{number}", number + 1
    return {"label": label, "from": called, **extract(pak, content, label, manifests, called)}


def remove(content, label, manifests):
    """Take out the files an import copied, and the folders that leaves empty."""
    content, path = Path(content), Path(manifests) / f"{label}.json"
    if not path.is_file():
        return []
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
        assert problems == ["broken.pak is not a pak this kit can read"], problems
        assert remove(root, "My_Map_2", lists) == ["data/lovika/levels/yard.json"]
        assert len(remove(root, "My_Map", lists)) == 3 and not imports(lists) and not list(lists.iterdir())
        assert sorted(p.name for p in root.rglob("*")) == ["blocks.json", "data", "desert", "levels", "lovika", "resourcepacks", "squidcoast.json"]
    print("ok")
