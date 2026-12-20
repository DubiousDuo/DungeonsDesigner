"""MemScan: reads (never writes) the memory of a running program of yours and lists the text keys written next to some
words you give it. Made to find which fields the game's level loader knows: its text keys sit side by side in the
unpacked program in memory, so the words around "visual-theme" are likely the other level fields.

    python memscan.py --process Dungeons-Win64-Shipping.exe --wait --out keys.txt

Start the game first (main menu is enough, give it a minute). Windows only. Nothing is changed in the game.
The output holds text from the game: keep it out of anything you publish.
"""
import argparse
import ctypes
import ctypes.wintypes as wt
import re
import subprocess
import sys
import time

PROCESS_QUERY_INFORMATION, PROCESS_VM_READ = 0x0400, 0x0010
MEM_COMMIT, MEM_IMAGE, MEM_PRIVATE, MEM_MAPPED = 0x1000, 0x1000000, 0x20000, 0x40000
PAGE_NOACCESS, PAGE_GUARD = 0x01, 0x100
READABLE = {0x02, 0x04, 0x08, 0x20, 0x40, 0x80}          # read-only, read-write, write-copy, execute variants

DEFAULT_SEEDS = ["visual-theme", "sound-theme", "loctable-id", "play-intro", "music-override", "ambience-level-id",
                 "require-matching-doors", "prop-density", "death-outside", "character-loadout"]
ID_SEEDS = ["lowertemple", "creeperwoods", "pumpkinpastures", "woodlandmansion", "thestronghold", "ancientdungeons",
            "mooncorecaverns", "SquidCoast", "CactiCanyon", "creepycrypt"]
REF_SEEDS = ["ambience-level-id", "loctable-id", "music-override", "play-intro", "character-loadout", "death-outside",
             "require-matching-doors", "level-header", "mission-mapping"]
KEY = re.compile(rb"[a-z][a-z0-9_]{1,30}(?:-[a-z0-9_]{1,30})+")
WIDE_KEY = re.compile(rb"(?:[a-z0-9_\-]\x00){4,64}")


class MBI(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_void_p), ("AllocationBase", ctypes.c_void_p), ("AllocationProtect", wt.DWORD),
                ("PartitionId", wt.WORD), ("RegionSize", ctypes.c_size_t), ("State", wt.DWORD),
                ("Protect", wt.DWORD), ("Type", wt.DWORD)]


k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.OpenProcess.restype = wt.HANDLE
k32.VirtualQueryEx.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.POINTER(MBI), ctypes.c_size_t]
k32.VirtualQueryEx.restype = ctypes.c_size_t
k32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
                                  ctypes.POINTER(ctypes.c_size_t)]


def find_pid(name):
    text = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {name}", "/FO", "CSV", "/NH"], capture_output=True,
                          text=True).stdout
    for line in text.splitlines():
        parts = [p.strip('"') for p in line.split('","')]
        if len(parts) > 1 and parts[0].lower() == name.lower():
            return int(parts[1])
    return None


def regions(handle):
    address, info = 0, MBI()
    while k32.VirtualQueryEx(handle, ctypes.c_void_p(address), ctypes.byref(info), ctypes.sizeof(info)):
        base, size = info.BaseAddress or 0, info.RegionSize
        if (info.State == MEM_COMMIT and info.Protect & 0xFF in READABLE and not info.Protect & (PAGE_GUARD | PAGE_NOACCESS)):
            yield base, size, info.Type, info.Protect, info.AllocationBase or 0
        address = base + size
        if address >= 0x7FFFFFFFFFFF:
            break


def read(handle, base, size):
    buffer = ctypes.create_string_buffer(size)
    got = ctypes.c_size_t(0)
    ok = k32.ReadProcessMemory(handle, ctypes.c_void_p(base), buffer, size, ctypes.byref(got))
    return buffer.raw[:got.value] if (ok or got.value) else b""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--process", default="Dungeons-Win64-Shipping.exe")
    ap.add_argument("--pid", type=int)
    ap.add_argument("--seed", action="append", help="a word to look for (several allowed); default: level-file keys")
    ap.add_argument("--wait", action="store_true", help="wait for the program to start, then a minute for it to unpack")
    ap.add_argument("--settle", type=int, default=75, help="seconds to wait after it starts (with --wait)")
    ap.add_argument("--around", type=int, default=6000, help="bytes read either side of a hit")
    ap.add_argument("--out", default="keys.txt")
    ap.add_argument("--ids", action="store_true", help="also look for level id words and print the strings round them")
    ap.add_argument("--refs", action="store_true", help="find the code that points at the key strings (rip-relative lea)")
    ap.add_argument("--dump", help="write the program image (as laid out in memory) to this file, for Ghidra")
    args = ap.parse_args()
    args.refs = args.refs or bool(args.dump)
    seeds = list(args.seed or DEFAULT_SEEDS)
    if args.ids:
        seeds += [w for w in ID_SEEDS if w not in seeds]

    pid = args.pid or find_pid(args.process)
    if not pid and args.wait:
        print(f"waiting for {args.process} ...", flush=True)
        while not pid:
            time.sleep(2)
            pid = find_pid(args.process)
        print(f"found it (pid {pid}); waiting {args.settle} s for it to unpack and load", flush=True)
        time.sleep(args.settle)
    if not pid:
        sys.exit(f"{args.process} is not running: start the game first (or use --wait)")
    handle = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
    if not handle:
        sys.exit(f"could not open process {pid} for reading (error {ctypes.get_last_error()})")

    needles = []
    for s in seeds:
        raw = s.encode("ascii")
        needles.append((s, "ascii", raw))
        needles.append((s, "utf16", raw.decode("ascii").encode("utf-16-le")))

    hits, scanned, started = [], 0, time.time()
    for base, size, kind, protect, _alloc in regions(handle):
        offset = 0
        while offset < size:
            length = min(size - offset, 32 * 1024 * 1024)
            chunk = read(handle, base + offset, length)
            scanned += len(chunk)
            for seed, form, needle in needles:
                at = chunk.find(needle)
                while at != -1:
                    hits.append((base + offset + at, kind, protect, seed, form))
                    at = chunk.find(needle, at + len(needle))
            offset += length
    print(f"scanned {scanned / 1e9:.2f} GB in {time.time() - started:.0f} s; {len(hits)} hits", flush=True)

    kinds = {MEM_IMAGE: "program image", MEM_PRIVATE: "private memory", MEM_MAPPED: "mapped file"}
    lines = [f"MemScan of {args.process} (pid {pid}) at {time.strftime('%Y-%m-%d %H:%M:%S')}",
             f"seeds: {', '.join(seeds)}", f"hits: {len(hits)}", ""]
    for seed in seeds:
        found = [h for h in hits if h[3] == seed]
        by_kind = {}
        for h in found:
            by_kind[kinds.get(h[1], hex(h[1]))] = by_kind.get(kinds.get(h[1], hex(h[1])), 0) + 1
        lines.append(f"{seed}: {len(found)} hits {by_kind}")
    lines.append("")

    # the keys written next to the hits that sit in the program image (its own string table), nearest first
    image_hits = [h for h in hits if h[1] == MEM_IMAGE]
    seen_groups, all_keys = set(), {}
    for address, kind, protect, seed, form in image_hits:
        group = address // 4096
        if group in seen_groups:
            continue
        seen_groups.add(group)
        data = read(handle, max(address - args.around, 0), args.around * 2 + 64)
        keys = [m.group(0).decode() for m in KEY.finditer(data)]
        wide = [m.group(0).decode("utf-16-le", "ignore") for m in WIDE_KEY.finditer(data)] if form == "utf16" else []
        lines.append(f"== around {seed} ({form}) at 0x{address:X} in the program image")
        lines.append("   " + ", ".join(dict.fromkeys(keys + [w for w in wide if "-" in w])))
        for k in keys:
            all_keys[k] = all_keys.get(k, 0) + 1
    lines += ["", f"== every hyphenated key near an image hit ({len(all_keys)}):"]
    lines += [f"   {k}" for k in sorted(all_keys)]
    if not image_hits:
        lines.append("(no hit in the program image: the seeds were found only in loaded data, or not at all)")
        private = [h for h in hits if h[1] != MEM_IMAGE][:6]
        for address, kind, protect, seed, form in private:
            lines.append(f"   other hit: {seed} ({form}) at 0x{address:X} in {kinds.get(kind, kind)}")
    if args.ids:
        lines += ["", "== strings round the level id words (program image only), in memory order"]
        done = set()
        for address, kind, protect, seed, form in image_hits:
            if seed not in ID_SEEDS or form != "ascii" or address // 2048 in done:
                continue
            done.add(address // 2048)
            data = read(handle, max(address - 1500, 0), 3100)
            words = [w.decode("ascii") for w in data.split(b"\x00") if len(w) >= 3 and all(32 <= c < 127 for c in w)]
            lines.append(f"-- around {seed} at 0x{address:X}")
            lines.append("   " + " | ".join(words))
    if args.refs:
        targets = {}
        for address, kind, protect, seed, form in image_hits:
            if (seed in REF_SEEDS or args.seed) and form == "ascii":
                targets[address] = seed
        lines += ["", f"== code that points at those key strings ({len(targets)} strings)"]
        bases = {}
        for base, size, kind, protect, alloc in regions(handle):
            if kind == MEM_IMAGE:
                bases[alloc] = bases.get(alloc, 0) + size
        exe_base = None
        for address in targets:
            for base, size, kind, protect, alloc in regions(handle):
                if kind == MEM_IMAGE and base <= address < base + size:
                    exe_base = alloc
                    break
            if exe_base:
                break
        lines.append(f"program image base 0x{(exe_base or 0):X}")
        found = {}
        lea = re.compile(rb"[\x48\x4C]\x8D[\x05\x0D\x15\x1D\x25\x2D\x35\x3D]", re.S)
        for base, size, kind, protect, alloc in regions(handle):
            if kind != MEM_IMAGE or alloc != exe_base or not protect & 0xF0:
                continue
            offset = 0
            while offset < size:
                length = min(size - offset, 32 * 1024 * 1024)
                chunk = read(handle, base + offset, length + 8)
                for m in lea.finditer(chunk):
                    at = m.start()
                    if at + 7 > len(chunk):
                        continue
                    disp = int.from_bytes(chunk[at + 3:at + 7], "little", signed=True)
                    target = base + offset + at + 7 + disp
                    if target in targets:
                        found.setdefault(targets[target], []).append(base + offset + at)
                offset += length
        for seed in (seeds if args.seed else REF_SEEDS):
            places = found.get(seed, [])
            lines.append(f"{seed}: {len(places)} references: " +
                         ", ".join(f"0x{a:X} (rva 0x{a - (exe_base or 0):X})" for a in places[:12]))
        everything = sorted(a for v in found.values() for a in v)
        blocks, last = [], None
        for a in everything:
            if last is None or a - last > 0x4000:
                blocks.append([a, a, 0])
            blocks[-1][1] = a
            blocks[-1][2] += 1
            last = a
        lines.append("clusters of references (likely the level-file parser):")
        for first, lastaddr, count in blocks:
            lines.append(f"   0x{first:X} .. 0x{lastaddr:X} (rva 0x{first - (exe_base or 0):X}), {count} references")
    if args.dump:
        total, written = 0, 0
        spans = []
        for base, size, kind, protect, alloc in regions(handle):
            if kind == MEM_IMAGE and alloc == exe_base:
                spans.append((alloc, base, size))
        if spans:
            lowest = min(a for a, _, _ in spans)
            mine = [(b, sz) for a, b, sz in spans if a == lowest]
            top = max(b + sz for b, sz in mine)
            lines.append(f"dump: image base 0x{lowest:X}, size 0x{top - lowest:X} ({(top - lowest) / 1e6:.0f} MB) -> {args.dump}")
            if top - lowest > 700 * 1024 * 1024:
                lines.append("dump skipped: image larger than 700 MB")
            else:
                with open(args.dump, "wb") as out:
                    for b, sz in sorted(mine):
                        out.seek(b - lowest)
                        out.write(read(handle, b, sz))
    with open(args.out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"written to {args.out}", flush=True)


if __name__ == "__main__":
    main()
