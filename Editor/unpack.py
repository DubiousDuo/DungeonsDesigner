"""Unpack the user's own copy of the game, with the AES key they paste in. No key is kept in this file.

Standard library only: AES comes from Windows itself (bcrypt.dll). Reads Unreal .pak versions 3 to 8.
    python unpack.py      a self-check that needs neither the game nor a key
"""
import ctypes
import hashlib
import shutil
import struct
import zlib
from pathlib import Path

MAGIC = 0x5A6F12E1
WRONG_KEY = "That key does not open the game's files. Check that it was copied whole."


def parse_key(text):
    """The 32 bytes of a key written as 64 hex digits, with or without 0x."""
    text = "".join(str(text).split()).strip("\"'")
    if text[:2].lower() == "0x":
        text = text[2:]
    try:
        key = bytes.fromhex(text)
    except ValueError:
        key = b""
    if len(key) != 32:
        raise ValueError("The key should be 64 characters, 0-9 and A-F, often written with 0x in front.")
    return key


class Aes:
    """AES-256 in ECB mode, which is how Unreal locks its paks."""

    def __init__(self, key):
        from ctypes import wintypes as W
        self.dll = ctypes.WinDLL("bcrypt")
        self.algorithm, self.key = W.HANDLE(), W.HANDLE()
        self.ok(self.dll.BCryptOpenAlgorithmProvider(ctypes.byref(self.algorithm), "AES", None, 0))
        mode = ctypes.create_unicode_buffer("ChainingModeECB")
        self.ok(self.dll.BCryptSetProperty(self.algorithm, "ChainingMode", mode, ctypes.sizeof(mode), 0))
        self.ok(self.dll.BCryptGenerateSymmetricKey(self.algorithm, ctypes.byref(self.key), None, 0, key, len(key), 0))

    def ok(self, status):
        if status:
            raise OSError(f"Windows refused to decrypt (status {status & 0xFFFFFFFF:08X})")

    def run(self, data, encrypt=False):
        work = self.dll.BCryptEncrypt if encrypt else self.dll.BCryptDecrypt
        out, done = ctypes.create_string_buffer(len(data)), ctypes.c_ulong()
        self.ok(work(self.key, data, len(data), None, None, 0, out, len(data), ctypes.byref(done), 0))
        return out.raw[:done.value]


def aligned(size):
    return (size + 15) & ~15


class Reader:
    def __init__(self, data):
        self.data, self.at = data, 0

    def take(self, layout):
        values = struct.unpack_from("<" + layout, self.data, self.at)
        self.at += struct.calcsize("<" + layout)
        return values if len(values) > 1 else values[0]

    def text(self):
        length = self.take("i")
        wide = length < 0
        size = -length * 2 if wide else length
        raw = self.data[self.at:self.at + size]
        self.at += size
        return raw.decode("utf-16-le" if wide else "utf-8", errors="replace").rstrip("\0")


def read_entry(r, version, short_method, methods):
    offset, size, unpacked = r.take("qqq")
    number = r.take("B" if short_method else "I")
    r.take("20s")
    blocks = []
    if number:
        blocks = [r.take("qq") for _ in range(r.take("I"))]
    locked, block_size = r.take("BI")
    if not number:
        method = None
    elif version >= 8:
        method = methods[number - 1].lower()
    else:
        method = "zlib" if number == 1 else f"method {number}"
    return {"offset": offset, "size": size, "unpacked": unpacked, "method": method, "blocks": blocks,
            "locked": bool(locked), "block_size": block_size}


def read_index(path, key):
    """(entries by name, version). key may be None for a pak that is not locked."""
    with open(path, "rb") as file:
        length = file.seek(0, 2)
        file.seek(max(0, length - 256))
        tail = file.read()
        at = tail.rfind(struct.pack("<I", MAGIC))
        if at < 1:
            raise ValueError(f"{Path(path).name} is not a pak this kit can read")
        _, version, offset, size = struct.unpack_from("<IiQQ", tail, at)
        digest = tail[at + 24:at + 44]
        if not 3 <= version <= 8:
            raise ValueError(f"{Path(path).name} is pak version {version}, which this kit does not read")
        rest = tail[at + 44:]
        methods = [rest[i:i + 32].split(b"\0")[0].decode("ascii", "replace") for i in range(0, len(rest), 32)]
        locked = version >= 4 and tail[at - 1] == 1
        file.seek(offset)
        index = file.read(aligned(size) if locked else size)
    if locked:
        if not key:
            raise ValueError("The game's files are locked: a key is needed.")
        index = Aes(key).run(index)[:size]
    if hashlib.sha1(index).digest() != digest:
        raise ValueError(WRONG_KEY if locked else f"{Path(path).name} is damaged")
    r = Reader(index)
    mount = r.text()
    short_method = version == 8 and len(methods) == 4
    entries = {}
    for _ in range(r.take("I")):
        name = r.text()
        entries[mount + name] = read_entry(r, version, short_method, methods)
    return entries, (version, short_method, methods)


def read_data(file, entry, shape, aes):
    """One file's bytes. Each is stored behind a second copy of its index record."""
    version, short_method, methods = shape
    file.seek(entry["offset"])
    head = Reader(file.read(64 + 16 * len(entry["blocks"])))
    read_entry(head, version, short_method, methods)

    def piece(at, size):
        file.seek(at)
        raw = file.read(aligned(size) if entry["locked"] else size)
        return aes.run(raw)[:size] if entry["locked"] else raw

    if not entry["method"]:
        data = piece(entry["offset"] + head.at, entry["size"])
    elif entry["method"] == "zlib":
        base = entry["offset"] if version >= 5 else 0
        data = b"".join(zlib.decompress(piece(base + start, end - start)) for start, end in entry["blocks"])
    else:
        raise ValueError(f"packed with {entry['method']}, which this kit does not read")
    if len(data) != entry["unpacked"]:
        raise ValueError("came out the wrong size")
    return data


def inside_content(name):
    """Where a pak's file goes under the Content folder, or None for anything else (and anything sly)."""
    parts = [p for p in name.replace("\\", "/").split("/") if p not in ("", ".")]
    while parts and parts[0] == "..":
        parts.pop(0)
    if len(parts) < 3 or parts[:2] != ["Dungeons", "Content"] or any(p == ".." or ":" in p for p in parts):
        return None
    return Path(*parts[2:])


def find_paks(folder):
    """The game's own paks, from the game's folder or any folder above them. Mods are left out."""
    folder = Path(folder)
    for paks in (folder, folder / "Dungeons" / "Content" / "Paks", folder / "Content" / "Paks"):
        found = sorted(paks.glob("pakchunk*.pak"), key=lambda p: (p.stem.endswith("_P"), p.name))
        if found:
            return found
    raise ValueError(f"No game files (pakchunk*.pak) in {folder}")


def unpack(paks, key, content, progress=lambda done, total: None):
    """Write every Content file of the paks under `content`. Files already there at full size are kept,
    so an unpack that was stopped carries on."""
    content = Path(content)
    wanted = {}                                     # where it goes -> (pak, entry, shape); later paks win
    for pak in paks:
        entries, shape = read_index(pak, key)
        for name, entry in entries.items():
            place = inside_content(name)
            if place:
                wanted[place] = (pak, entry, shape)
    total = sum(entry["unpacked"] for _, entry, _ in wanted.values())
    missing = sum(entry["unpacked"] for place, (_, entry, _) in wanted.items()
                  if not (content / place).is_file() or (content / place).stat().st_size != entry["unpacked"])
    content.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(content).free
    if missing + (200 << 20) > free:
        raise ValueError(f"Not enough room: {missing / 1e9:.1f} GB needed, {free / 1e9:.1f} GB free there.")
    aes = Aes(key) if key else None
    done, open_pak, file = 0, None, None
    try:
        for place, (pak, entry, shape) in sorted(wanted.items(), key=lambda kv: (str(kv[1][0]), kv[1][1]["offset"])):
            target = content / place
            if not target.is_file() or target.stat().st_size != entry["unpacked"]:
                if pak != open_pak:
                    if file:
                        file.close()
                    file, open_pak = open(pak, "rb"), pak
                try:
                    data = read_data(file, entry, shape, aes)
                except (ValueError, zlib.error) as e:
                    raise ValueError(f"{place.as_posix()}: {e}") from None
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
            done += entry["unpacked"]
            progress(done, total)
    finally:
        if file:
            file.close()
    return len(wanted)


if __name__ == "__main__":
    import os
    import tempfile
    # the AES-256 example from FIPS-197
    assert Aes(bytes(range(32))).run(bytes.fromhex("8ea2b7ca516745bfeafc49904b496089")) == bytes.fromhex(
        "00112233445566778899aabbccddeeff")
    assert parse_key("0x" + "ab" * 32) == bytes([0xAB]) * 32
    assert inside_content("../../../Dungeons/Content/a/b.json") == Path("a/b.json")
    assert inside_content("../../../Dungeons/Content/../../x") is None

    # a made-up locked pak, laid out as the game's are, under a random key
    key = os.urandom(32)
    aes = Aes(key)

    def pad(data):
        return data + b"\0" * (aligned(len(data)) - len(data))

    def string(value):
        return struct.pack("<i", len(value) + 1) + value.encode() + b"\0"

    body, records = bytearray(), []
    for name, data, locked in (("data/a.json", b"{}" * 33, False), ("Decor/b.uasset", os.urandom(5000), True)):
        def record(offset):
            return struct.pack("<qqqB20sBI", offset, len(data), len(data), 0, b"\0" * 20, locked, 0)
        records.append(string("Dungeons/Content/" + name) + record(len(body)))
        body += record(0) + (aes.run(pad(data), encrypt=True) if locked else data)
    index = string("../../../") + struct.pack("<I", len(records)) + b"".join(records)
    footer = (bytes(16) + b"\x01" + struct.pack("<IiQQ20s", MAGIC, 8, len(body), len(index),
                                               hashlib.sha1(index).digest()) + bytes(128))
    with tempfile.TemporaryDirectory() as temp:
        pak = Path(temp) / "pakchunk0-test.pak"
        pak.write_bytes(bytes(body) + aes.run(pad(index), encrypt=True) + footer)
        out = Path(temp) / "Content"
        assert unpack(find_paks(temp), key, out) == 2
        assert (out / "data" / "a.json").read_bytes() == b"{}" * 33
        assert (out / "Decor" / "b.uasset").stat().st_size == 5000
        try:
            read_index(pak, os.urandom(32))
        except ValueError as e:
            assert str(e) == WRONG_KEY
        else:
            raise AssertionError("a wrong key was accepted")
    print("ok")
