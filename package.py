"""Make the download: Builds/DungeonsDesigner-<version>.zip

    python package.py 0.9

Only files git knows, and only those listed below, go in, and the guide. Commit first, so the zip matches a commit.
"""
import hashlib
import re
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHIPPED = ("Editor/", "Native/RewardFix/", "README.md", "LICENSE")          # everything else stays home
GUIDE = "Editor/web/guide.md"                                                # not in the repository, but in the download
GAME_TYPES = {".pak", ".uasset", ".uexp", ".ubulk", ".umap"}
KEY_LIKE = re.compile(rb"(?<![0-9A-Fa-f])[0-9A-Fa-f]{64}(?![0-9A-Fa-f])")


def published_hashes():
    """The SHA-256 of each .dll the download ships. A README may print it, so a 64-digit number that is one of these
    is not taken for a key."""
    return {hashlib.sha256(p.read_bytes()).hexdigest().encode() for p in (HERE / "Editor").rglob("*.dll")}


def git(*args):
    return subprocess.run(["git", "-C", str(HERE), *args], capture_output=True, check=True).stdout.decode()


def main():
    if len(sys.argv) != 2 or not re.fullmatch(r"[0-9][0-9A-Za-z.\-]*", sys.argv[1]):
        sys.exit("Say which version, for example: python package.py 0.9")
    version = sys.argv[1]
    if changed := git("status", "--porcelain", "--", *SHIPPED).strip():
        sys.exit(f"Commit these first:\n{changed}")
    if not (HERE / GUIDE).is_file():
        sys.exit(f"{GUIDE} is missing: the Guide button would have nothing to show.")
    names = sorted({n for n in git("ls-files", "-z").split("\0") if n and n.startswith(SHIPPED)} | {GUIDE})
    for name in names:
        path = HERE / name
        if path.suffix.lower() in GAME_TYPES or path.name == "settings.json" or any(
                found.lower() not in published_hashes() for found in KEY_LIKE.findall(path.read_bytes())):
            sys.exit(f"Not packaged: {name} looks like a game file or holds a key.")
    out = HERE / "Builds" / f"DungeonsDesigner-{version}.zip"
    out.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zipped:
        for name in names:
            zipped.write(HERE / name, f"DungeonsDesigner/{name}")
    print(f"{out}  ({len(names)} files, {out.stat().st_size // 1024} KB)")
    if "LICENSE" not in names:
        print("Note: there is no LICENSE file yet.")


if __name__ == "__main__":
    main()
