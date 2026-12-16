"""Read the block list (number -> name) from your own copy of the game.

The game's code is only readable while it runs, so start the game (any screen)
and run this. It reads the game's memory and changes nothing in it. The result
replaces blockids.json. Run it again after a game update.

  python update_block_list.py                   read the running game
  python update_block_list.py --image dump.img  read a saved memory image
"""
import argparse
import ctypes
import json
import re
import struct
import sys
from ctypes import wintypes as W
from pathlib import Path

GAME = "Dungeons-Win64-Shipping.exe"
OUT = Path(__file__).resolve().parent / "blockids.json"


class Entry(ctypes.Structure):                       # PROCESSENTRY32W
    _fields_ = [("size", W.DWORD), ("usage", W.DWORD), ("pid", W.DWORD), ("heap", ctypes.c_size_t),
                ("module", W.DWORD), ("threads", W.DWORD), ("parent", W.DWORD), ("pri", W.LONG),
                ("flags", W.DWORD), ("name", W.WCHAR * 260)]


class Module(ctypes.Structure):                      # MODULEENTRY32W
    _fields_ = [("size", W.DWORD), ("id", W.DWORD), ("pid", W.DWORD), ("g", W.DWORD), ("p", W.DWORD),
                ("base", ctypes.c_void_p), ("length", W.DWORD), ("handle", W.HMODULE),
                ("name", W.WCHAR * 256), ("path", W.WCHAR * 260)]


def read_running_game(process_name=GAME):
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateToolhelp32Snapshot.restype = k.OpenProcess.restype = W.HANDLE
    k.ReadProcessMemory.argtypes = [W.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
                                    ctypes.POINTER(ctypes.c_size_t)]

    def walk(flags, pid, record, first, following):
        snap = k.CreateToolhelp32Snapshot(flags, pid)
        item = record()
        item.size = ctypes.sizeof(record)
        ok = first(W.HANDLE(snap), ctypes.byref(item))
        while ok:
            yield item
            ok = following(W.HANDLE(snap), ctypes.byref(item))
        k.CloseHandle(W.HANDLE(snap))

    pid = next((e.pid for e in walk(2, 0, Entry, k.Process32FirstW, k.Process32NextW)
                if e.name.lower() == process_name.lower()), None)
    if pid is None:
        sys.exit(f"{process_name} is not running. Start the game, then run this again.")
    base, length = next((m.base, m.length) for m in walk(0x18, pid, Module, k.Module32FirstW, k.Module32NextW)
                        if m.name.lower() == process_name.lower())
    handle = k.OpenProcess(0x0410, False, pid)       # query information + read memory only
    if not handle:
        sys.exit(f"Could not open the game for reading (error {ctypes.get_last_error()}).")
    image = bytearray(length)
    got = ctypes.c_size_t()
    for offset in range(0, length, 0x1000):          # page by page, so one unreadable page costs one page
        chunk = (ctypes.c_char * min(0x1000, length - offset))()
        if k.ReadProcessMemory(handle, base + offset, chunk, len(chunk), ctypes.byref(got)):
            image[offset : offset + got.value] = chunk.raw[: got.value]
    k.CloseHandle(W.HANDLE(handle))
    return bytes(image)


def block_table(d):
    """Find each block registration: a number stored on the stack, next to the block's name."""
    def text(at):
        end = d.find(b"\0", at, at + 64)
        s = d[at:end] if 0 <= at < end else b""
        return s.decode() if re.fullmatch(rb"[A-Za-z_][\w.:]*", s) else None

    def target(at):                                  # address named by the 4 bytes at "at"
        return at + 4 + struct.unpack_from("<i", d, at)[0]

    found = []                                       # (where, number or None, name)
    # form A:  mov [rsp+N], number ... lea rdx,[rsp+N] ; lea rcx,[name] ; call
    for m in re.finditer(rb"\x48\x8d\x54\x24(.)\x48\x8d\x0d(?=....\xe8)", d, re.S):
        name = text(target(m.end()))
        if not name:
            continue
        slot, before = re.escape(m.group(1)), d[max(0, m.start() - 48) : m.start()]
        stores = list(re.finditer(rb"\xc7\x44\x24" + slot + rb"(....)|\x89[\x44\x4c\x54\x5c\x6c\x74\x7c]\x24" + slot,
                                  before, re.S))
        if stores:
            number = struct.unpack("<i", stores[-1].group(1))[0] if stores[-1].group(1) else None
            found.append((m.start(), number, name))
    # form B:  mov [rbp+N], number ... lea r8,[rbp+N] ; lea rdx,[name]
    # The compiler sometimes puts other work (a call, say) between the number and the name.
    for m in re.finditer(rb"\x4c\x8d(?:\x45(.)|\x85(....))\x48\x8d\x15(?=....)", d, re.S):
        name = text(target(m.end()))
        if not name:
            continue
        store = rb"\xc7\x45" + re.escape(m.group(1)) if m.group(1) else rb"\xc7\x85" + re.escape(m.group(2))
        stores = list(re.finditer(store + rb"(....)", d[max(0, m.start() - 48) : m.start()], re.S))
        if stores:
            found.append((m.start(), struct.unpack("<i", stores[-1].group(1))[0], name))

    # The registry is one long run of these. Other code with the same shape is scattered.
    runs = []
    for item in sorted(found):
        if runs and item[0] - runs[-1][-1][0] < 0x2000:
            runs[-1].append(item)
        else:
            runs.append([item])
    registry = next((r for r in sorted(runs, key=len, reverse=True) if any(n == "diamond_block" for _, _, n in r)), [])
    table = {0: "air"}
    for _, number, name in registry:
        if number is None:
            number = {"stone": 1}.get(name)          # number held in a CPU register: only stone
        if number is not None and 0 < number < 4096:
            table.setdefault(number, name)
    return table


def stage_keys(d):
    """The unlock names the game's code knows, such as blacksmith_lvl2 (stored as wide text)."""
    words = (m.group().decode("utf-16le") for m in re.finditer(rb"(?:[a-z_]\x00){4,}(?:[0-9]\x00)?(?:[a-z_]\x00)*", d))
    return sorted({w for w in words if re.fullmatch(r"[a-z_]+_(lvl[0-9]|unlocked)", w)})


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--image", type=Path, help="saved memory image instead of the running game")
    args = parser.parse_args()
    image = args.image.read_bytes() if args.image else read_running_game()
    table = block_table(image)
    if len(table) < 200 or table.get(57) != "diamond_block" or table.get(5) != "planks":
        sys.exit(f"Only {len(table)} blocks found and they don't look right; blockids.json was left unchanged.")
    OUT.write_text(json.dumps({"_about": "Block number to name, read from the game by update_block_list.py.",
                               "names": {str(n): table[n] for n in sorted(table)}}, indent=0), encoding="utf-8")
    print(f"{len(table)} blocks, numbers 0 to {max(table)}, written to {OUT.name}")
    keys = stage_keys(image)
    if keys:
        (OUT.parent / "stagekeys.json").write_text(json.dumps(
            {"_about": "Shop unlock names found in the game's code.", "keys": keys}, indent=0), encoding="utf-8")
        print(f"{len(keys)} shop unlock names written to stagekeys.json")


if __name__ == "__main__":
    main()
