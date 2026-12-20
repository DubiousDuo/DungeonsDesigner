"""DebugCapture: saves the text a program sends to Windows' debug output (OutputDebugString), without attaching a
debugger and without touching the program. The same thing Sysinternals DebugView does for "Win32" capture.

    python debugcapture.py --process Dungeons-Win64-Shipping.exe --out gamelog.txt

Start it BEFORE the game (or any time before the thing you want to see). Press Ctrl+C to stop.
Only one program can read the debug output at a time: close DebugView or a debugger first.
Windows only, same Windows session as the game, no administrator rights needed.
The output holds text from the game: keep it out of anything you publish.
"""
import argparse
import ctypes
import ctypes.wintypes as wt
import subprocess
import sys
import time

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.CreateEventW.restype = wt.HANDLE
k32.CreateFileMappingW.restype = wt.HANDLE
k32.CreateFileMappingW.argtypes = [wt.HANDLE, ctypes.c_void_p, wt.DWORD, wt.DWORD, wt.DWORD, wt.LPCWSTR]
k32.MapViewOfFile.restype = ctypes.c_void_p
k32.MapViewOfFile.argtypes = [wt.HANDLE, wt.DWORD, wt.DWORD, wt.DWORD, ctypes.c_size_t]
k32.WaitForSingleObject.argtypes = [wt.HANDLE, wt.DWORD]
PAGE_READWRITE, FILE_MAP_READ = 0x04, 0x04
ERROR_ALREADY_EXISTS = 183


def pids_of(name):
    text = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {name}", "/FO", "CSV", "/NH"], capture_output=True,
                          text=True).stdout
    out = set()
    for line in text.splitlines():
        parts = [p.strip('"') for p in line.split('","')]
        if len(parts) > 1 and parts[0].lower() == name.lower():
            out.add(int(parts[1]))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--process", default="", help="only keep text from this program (default: keep everything)")
    ap.add_argument("--out", default="gamelog.txt")
    ap.add_argument("--seconds", type=int, default=0, help="stop after this many seconds (default: until Ctrl+C)")
    args = ap.parse_args()

    ready = k32.CreateEventW(None, False, False, "DBWIN_BUFFER_READY")
    if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
        print("note: another program is already listening to debug output (DebugView or a debugger?). "
              "Only one can read at a time; close it if nothing arrives.", flush=True)
    data = k32.CreateEventW(None, False, False, "DBWIN_DATA_READY")
    mapping = k32.CreateFileMappingW(wt.HANDLE(-1), None, PAGE_READWRITE, 0, 4096, "DBWIN_BUFFER")
    if not mapping:
        sys.exit(f"could not create the debug buffer (error {ctypes.get_last_error()})")
    view = k32.MapViewOfFile(mapping, FILE_MAP_READ, 0, 0, 4096)
    if not view:
        sys.exit(f"could not map the debug buffer (error {ctypes.get_last_error()})")

    want = set()
    last_scan = 0.0
    started, kept, seen = time.time(), 0, 0
    print(f"listening{' for ' + args.process if args.process else ''}; writing to {args.out}; Ctrl+C to stop", flush=True)
    with open(args.out, "a", encoding="utf-8", errors="replace") as out:
        out.write(f"# DebugCapture started {time.strftime('%Y-%m-%d %H:%M:%S')} filter={args.process or 'none'}\n")
        try:
            while not args.seconds or time.time() - started < args.seconds:
                k32.SetEvent(ready)
                if k32.WaitForSingleObject(data, 500) != 0:
                    continue
                raw = ctypes.string_at(view, 4096)
                pid = int.from_bytes(raw[:4], "little")
                text = raw[4:].split(b"\0")[0].decode("utf-8", "replace").rstrip("\r\n")
                seen += 1
                if args.process:
                    if time.time() - last_scan > 2 and pid not in want:
                        want = pids_of(args.process)
                        last_scan = time.time()
                    if pid not in want:
                        continue
                kept += 1
                out.write(f"{time.strftime('%H:%M:%S')} [{pid}] {text}\n")
                out.flush()
        except KeyboardInterrupt:
            pass
        out.write(f"# stopped; {kept} lines kept of {seen} seen\n")
    print(f"stopped: {kept} lines kept ({seen} seen) -> {args.out}", flush=True)


if __name__ == "__main__":
    main()
