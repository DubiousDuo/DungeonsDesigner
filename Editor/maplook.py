"""How a map of the user's own looks in the game: its name, story, objective words and loading picture.

The map is started through Creeper Woods, so these are Creeper Woods' own words and pictures, changed in a copy:
the game's text file (with the new strings added at its end, and the keys that matter pointed at them) and the two
loading pictures it shows. They go in the same .pak as the map, so taking the mod out gives Creeper Woods back.
The kit keeps no game files: both are read from the user's own extracted ones when the map is built.
"""
import base64
import io
import re
import struct
from pathlib import Path

LOCRES = "Localization/Game/en/Game.locres"
PICTURES = ["UI/Materials/LoadingScreens/loadingCreeperWoods", "UI/Materials/LoadingScreens/Loading_CreeperwoodsA"]
SIZE = (1920, 1080)
DXT1_BYTES = SIZE[0] * SIZE[1] // 2

# what the user can set: field -> (the game's text keys it fills, longest it may be)
FIELDS = {
    "name": ([("Mission", "creeperwoods_name"), ("creeperwoodsLabels", "name_the_escape")], 40),
    "story_title": ([("Mission", "creeperwoods_title")], 60),
    "story": ([("Mission", "creeperwoods_contents")], 600),
    "finish": ([("creeperwoodsLabels", "description_find_the_exit")], 60),
    "fight": ([("creeperwoodsLabels", "description_survice")], 60),
}


def clean(value, longest):
    """Text as it can go in the game: one line of ordinary characters, no longer than `longest`."""
    text = "".join(c if c.isprintable() else " " for c in str(value or ""))
    return " ".join(text.split())[:longest]


# the fields a mission's own text keys hold; a map with a mission number of its own gets keys of its own for them
OWN_KEYS = {"name": "name", "story_title": "title", "story": "contents"}


def wanted(look, own=False):
    """{(namespace, key): new text} for the fields that have text. own: a map with a number of its own, whose name and
    story are keys of its own (see added), so Creeper Woods' are left alone."""
    out = {}
    for field, (keys, longest) in FIELDS.items():
        if own and field in OWN_KEYS:
            continue
        text = clean(look.get(field), longest)
        if text:
            out.update({key: text for key in keys})
    return out


RARITIES = ("COMMON", "RARE", "UNIQUE")
TYPES = ("MELEE", "RANGED", "ARMOR", "ARTIFACT")
NAME = re.compile(r"[a-z][a-z_]{0,29}")


# number settings: field -> (lowest, highest, whole numbers only, what it is)
NUMBERS = {
    "speed": (0.25, 3, False, "speed"),
    "damage": (0.1, 5, False, "damage dealt by players"),
    "health": (0.1, 5, False, "player health"),
    "mob_speed": (0.25, 3, False, "mob speed"),
    "emerald_health": (0, 100, False, "health from emeralds"),
    "lives": (0, 9, True, "starting lives"),
}
# settings the game writes as "share -> name": field -> (its share field, the game's key)
PAIRS = {"mob_enchant": "mob_chance", "replace_melee": "replace_melee_chance", "replace_ranged": "replace_ranged_chance"}
NAMES = ("player_enchant",) + tuple(PAIRS)


def clean_trial(values):
    """The reward and modifier settings the page sent, held to what is allowed: {field: text}, only fields with a
    value. rarity, type; the NUMBERS; player_enchant and the PAIRS take the game's own lower-case names (ricochet,
    freezing, witch), the PAIRS with a share from 0 to 1 (0.5 if none was given)."""
    values = values or {}
    out = {}
    for field, allowed in (("rarity", RARITIES), ("type", TYPES)):
        text = str(values.get(field) or "").upper()
        if text:
            if text not in allowed:
                raise ValueError(f"no {field} called {text}")
            out[field] = text
    for field, (low, high, whole, what) in NUMBERS.items():
        if str(values.get(field) or "").strip():
            number = float(values[field])
            if not low <= number <= high or (whole and number != int(number)):
                raise ValueError(f"{what} goes from {low:g} to {high:g}" + (", whole numbers" if whole else ""))
            out[field] = f"{number:g}"
    for field in NAMES:
        text = str(values.get(field) or "").strip().lower()
        if text:
            if not NAME.fullmatch(text):
                raise ValueError(f"{field}: use the game's own name, such as ricochet, freezing or witch")
            out[field] = text
    for field, share in PAIRS.items():
        if field in out:
            text = str(values.get(share) or "").strip()
            chance = float(text) if text else 0.5
            if not 0 <= chance <= 1:
                raise ValueError("a share of mobs goes from 0 to 1")
            out[share] = f"{chance:g}"
    return out


# The reward and modifiers settings lend the map one of the game's daily trial definitions (see gamemod/main.lua). That
# was never seen working in the game (2026-12-20 test: nothing changed), so 0.1 leaves it out: the dialog part is hidden
# and nothing is installed for it. Set True to bring it back while it is worked on.
TRIALS = False


def trial_lines(values):
    """The lines of trial.txt for the script: the paired settings joined the way the game writes them."""
    if not TRIALS:
        return {}
    out = dict(clean_trial(values))
    for field, share in PAIRS.items():
        if field in out:
            out[field] = f"{out.pop(share)} -> {out[field]}"
    return out


def patch_locres(data, changes):
    """A .locres with new text for some keys. Each gets a string of its own at the end of the string list, so keys
    that happen to share the old text keep it. The hashes of the source text stay, so the game still accepts them."""
    out = bytearray(data)
    at = 16

    def take(fmt):
        nonlocal at
        value = struct.unpack_from("<" + fmt, data, at)[0]
        at += struct.calcsize("<" + fmt)
        return value

    def text():
        nonlocal at
        n = take("i")
        raw = data[at:at + (n if n >= 0 else -n * 2)]
        at += len(raw)
        return raw.decode("latin-1" if n >= 0 else "utf-16-le").rstrip("\0")

    version, strings_at = take("B"), take("q")
    if version != 2:
        raise ValueError(f"text file version {version}: only version 2 is handled")
    take("i")
    places = {}
    for _ in range(take("I")):
        take("I")
        space = text()
        for _ in range(take("I")):
            take("I")
            key = text()
            take("I")
            if (space, key) in changes:
                places[space, key] = at
            take("i")
    missing = set(changes) - set(places)
    if missing:
        raise ValueError(f"not in the game's text: {sorted(missing)}")
    at = strings_at
    count = take("i")
    for _ in range(count):
        text()
        take("i")
    if at != len(data):
        raise ValueError("the string list is not at the end of the text file")
    for number, (where, position) in enumerate(places.items()):
        new = changes[where] + "\0"
        wide = not new.isascii()
        out += struct.pack("<i", -len(new) if wide else len(new))
        out += new.encode("utf-16-le" if wide else "ascii") + struct.pack("<i", 1)
        struct.pack_into("<i", out, position, count + number)
    struct.pack_into("<i", out, strings_at, count + len(places))
    return bytes(out)


def _text_hash(text):
    """The text file's hash of a key (checked against all 160 keys of the game's own "Mission" table): a CRC-32 with the
    reflected table, run over four bytes for each character, started from all ones and inverted at the end."""
    crc = 0xFFFFFFFF
    for char in text:
        value = ord(char)
        for _ in range(4):
            crc = (crc >> 8) ^ _TABLE[(crc ^ value) & 0xFF]
            value >>= 8
    return ~crc & 0xFFFFFFFF


_TABLE = []
for _i in range(256):
    _c = _i
    for _ in range(8):
        _c = (_c >> 1) ^ 0xEDB88320 if _c & 1 else _c >> 1
    _TABLE.append(_c)


def _fstring(text):
    new = text + "\0"
    wide = not new.isascii()
    return struct.pack("<i", -len(new) if wide else len(new)) + new.encode("utf-16-le" if wide else "ascii")


def spaces(data):
    """The names of the tables in a .locres."""
    at, found = 16 + 1 + 8 + 4, set()

    def text():
        nonlocal at
        n = struct.unpack_from("<i", data, at)[0]
        at += 4
        raw = data[at:at + (n if n >= 0 else -n * 2)]
        at += len(raw)
        return raw.decode("latin-1" if n >= 0 else "utf-16-le").rstrip("\0")

    count = struct.unpack_from("<I", data, at)[0]
    at += 4
    for _ in range(count):
        at += 4
        found.add(text())
        keys = struct.unpack_from("<I", data, at)[0]
        at += 4
        for _ in range(keys):
            at += 4
            text()
            at += 8
    return found


def add_keys(data, new):
    """A .locres with keys that did not exist, each with its text. new: {(namespace, key): text}. A key that is already
    there is left as it is (patch_locres changes those). The namespace must exist."""
    if data[16] != 2:
        raise ValueError(f"text file version {data[16]}: only version 2 is handled")
    at = 16

    def take(fmt):
        nonlocal at
        value = struct.unpack_from("<" + fmt, data, at)[0]
        at += struct.calcsize("<" + fmt)
        return value

    def text():
        nonlocal at
        n = take("i")
        raw = data[at:at + (n if n >= 0 else -n * 2)]
        at += len(raw)
        return raw.decode("latin-1" if n >= 0 else "utf-16-le").rstrip("\0")

    take("B")
    strings_at = take("q")
    total = take("i")
    spaces = {}
    order = []
    for _ in range(take("I")):
        space_hash, space = take("I"), text()
        keys = []
        for _ in range(take("I")):
            key_hash, key, source_hash, index = take("I"), text(), take("I"), take("i")
            keys.append((key_hash, key, source_hash, index))
        spaces[space] = (space_hash, keys)
        order.append(space)
    at = strings_at
    strings = []
    for _ in range(take("i")):
        strings.append((text(), take("i")))
    if at != len(data):
        raise ValueError("the string list is not at the end of the text file")
    missing = {space for space, _ in new} - set(spaces)
    if missing:
        raise ValueError(f"not in the game's text: {sorted(missing)}")
    added = 0
    for (space, key), words in new.items():
        keys = spaces[space][1]
        if any(k[1] == key for k in keys):
            continue
        strings.append((words, 1))
        keys.append((_text_hash(key), key, _text_hash(words), len(strings) - 1))
        added += 1
    out = bytearray(data[:16]) + struct.pack("<B", 2)
    out += b"\0" * 8 + struct.pack("<i", total + added)                    # the string list's place is filled in below
    out += struct.pack("<I", len(order))
    for space in order:
        space_hash, keys = spaces[space]
        out += struct.pack("<I", space_hash) + _fstring(space) + struct.pack("<I", len(keys))
        for key_hash, key, source_hash, index in keys:
            out += struct.pack("<I", key_hash) + _fstring(key) + struct.pack("<Ii", source_hash, index)
    struct.pack_into("<q", out, 17, len(out))
    out += struct.pack("<i", len(strings))
    for words, count in strings:
        out += _fstring(words) + struct.pack("<i", count)
    return bytes(out)


def patch_texture(uexp, pixels):
    """A cooked one-mip 1920x1080 DXT1 texture with its pixels replaced (`pixels`: 1,036,800 bytes of blocks, rows
    from the top); nothing else changes."""
    if len(pixels) != DXT1_BYTES:
        raise ValueError("the picture is not the size of a loading picture")
    at = uexp.find(b"PF_DXT1\0")
    head = struct.pack("<ii", DXT1_BYTES, DXT1_BYTES)       # the mip's two sizes, just before its offset and pixels
    sizes = uexp.find(head, at)
    if at < 0 or sizes < 0:
        raise ValueError("not the kind of texture expected")
    start = sizes + len(head) + 8                           # past the 64-bit offset
    if struct.unpack_from("<ii", uexp, start + DXT1_BYTES) != SIZE:
        raise ValueError("the pixels would not land where they should")
    return uexp[:start] + pixels + uexp[start + DXT1_BYTES:]


def current_text(content, mods, inside, skip=()):
    """The text file the game would use now: that of the last mod by name that has one (leaving out `skip`, the
    names of our own paks), else the game's own. The new text goes on top of that, so other mods' words stay."""
    from unpack import read_index, read_data
    found = sorted((p for p in Path(mods).glob("*.pak") if p.name not in skip), key=lambda p: p.name.lower(),
                   reverse=True) if mods and Path(mods).is_dir() else []
    for pak in found:
        entries, shape = read_index(pak, None)
        for name, entry in entries.items():
            if name.endswith(inside):
                with open(pak, "rb") as file:
                    return read_data(file, entry, shape, None), pak.name
    return (Path(content) / inside).read_bytes(), None


def own_words(look, level, number=None):
    """{(namespace, key): text} for a map with a mission number of its own: its name, story title and story under the
    keys the game builds from the level's name (level: "designer_<name>"), e.g. Mission / designer_my_arena_name, and
    from the number's own name in the game's list (designer_slot_<number>), which the entry goes back to as the
    level starts."""
    out = {}
    for field, ending in OWN_KEYS.items():
        text = clean(look.get(field), FIELDS[field][1])
        if text:
            for owner in (level, f"designer_slot_{number}" if number else None):
                if owner:
                    out[("Mission", f"{owner}_{ending}")] = text
    return out


def files(content, mods, look, picture=None, skip=(), level=None, number=None, stock_only=False):
    """The files that give a map its look: ({path in the pak: bytes}, the mod whose text was built on or None).
    level: for a map with a number of its own, the name of its level file. stock_only: build on the game's own text,
    not another mod's (the Mod Manager combines the mods' text, from what each changed, so each pak holds only its own)."""
    content = Path(content)
    changes = wanted(look, bool(level))
    adds = own_words(look, level, number) if level else {}
    out, based = {}, None
    if changes or adds:
        data, based = current_text(content, None if stock_only else mods, LOCRES, skip)
        if changes:
            data = patch_locres(data, changes)
        if adds:
            data = add_keys(data, adds)
        out[f"Dungeons/Content/{LOCRES}"] = data
    if picture:
        for name in PICTURES:
            out[f"Dungeons/Content/{name}.uasset"] = (content / f"{name}.uasset").read_bytes()
            out[f"Dungeons/Content/{name}.uexp"] = patch_texture((content / f"{name}.uexp").read_bytes(), picture)
    return out, based


def from_base64(text):
    """Pixels sent by the page: raw DXT1 blocks."""
    pixels = base64.b64decode(text, validate=True)
    if len(pixels) != DXT1_BYTES:
        raise ValueError("the picture is not the size of a loading picture")
    return pixels


def decoded(pixels, step=8):
    """The picture as a small list of rows of (r, g, b), for tests: every `step`th block."""
    def colour(value):
        return ((value >> 11) * 255 // 31, ((value >> 5) & 63) * 255 // 63, (value & 31) * 255 // 31)
    rows = []
    wide = SIZE[0] // 4
    for by in range(0, SIZE[1] // 4, step):
        row = []
        for bx in range(0, wide, step):
            block = pixels[(by * wide + bx) * 8:(by * wide + bx) * 8 + 8]
            c0, c1 = struct.unpack_from("<HH", block)
            a, b = colour(c0), colour(c1)
            palette = [a, b, tuple((2 * x + y) // 3 for x, y in zip(a, b)), tuple((x + 2 * y) // 3 for x, y in zip(a, b))] \
                if c0 > c1 else [a, b, tuple((x + y) // 2 for x, y in zip(a, b)), (0, 0, 0)]
            row.append(palette[block[4] & 3])
        rows.append(row)
    return rows
