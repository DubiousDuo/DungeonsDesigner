"""Block Groups: boxes of blocks saved by name, one file each in DevKit/Block Groups, usable in any map."""
import json
import re

import edits

LIMIT = 131072                                                # the same most blocks as one selection
NAME = re.compile(r"[^\W_][\w \-]{0,39}")
RESERVED = re.compile(r"(con|prn|aux|nul|com\d|lpt\d)", re.I)    # not allowed as file names on Windows


def folder(devkit):
    """Where they are kept. They were first saved in "Prefabs": those come along."""
    new, old = devkit / "Block Groups", devkit / "Prefabs"
    if old.is_dir() and not new.exists():
        old.rename(new)
    return new


def _path(folder, name):
    if not isinstance(name, str) or not NAME.fullmatch(name.strip()) or RESERVED.fullmatch(name.strip()):
        raise ValueError("That name can't be used. Use up to 40 letters, numbers, spaces, - and _")
    return folder / f"{name.strip()}.json"


def listing(folder):
    out = []
    for path in sorted(folder.glob("*.json"), key=lambda p: p.name.lower()):
        try:
            out.append({"name": path.stem, "size": json.loads(path.read_text(encoding="utf-8"))["size"]})
        except (OSError, ValueError, KeyError):
            continue                                          # one damaged file must not hide the rest
    return out


def load(folder, name):
    return json.loads(_path(folder, name).read_text(encoding="utf-8"))


def save(folder, name, size, ids, data, replace=False):
    try:
        path = _path(folder, name)
    except ValueError as problem:                       # the user typed it, so it is no crash
        return {"error": f"{problem}."}
    total = size[0] * size[1] * size[2]
    if not (len(size) == 3 and all(isinstance(v, int) and v > 0 for v in size) and total <= LIMIT
            and len(ids) == total == len(data)
            and all(0 <= v < 65536 for v in ids) and all(0 <= v < 16 for v in data)):
        raise ValueError("that is not a box of blocks")
    if path.exists() and not replace:
        return {"exists": True}
    folder.mkdir(parents=True, exist_ok=True)
    fresh = path.with_suffix(".tmp")
    fresh.write_text(json.dumps({"size": size, "ids": ids, "data": data}, separators=(",", ":")), encoding="utf-8")
    edits.swap_in(fresh, path)
    return {"saved": path.stem}


def remove(folder, name):
    _path(folder, name).unlink(missing_ok=True)
    return {"removed": name}
