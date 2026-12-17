"""The first-run screen's side: what the user chose, kept in DevKit/settings.json, and the unpacking.

settings.json holds the user's own key. It stays on their PC and must never go into a download.
"""
import json
import threading
from pathlib import Path

import edits
import unpack
from home import HOME

HERE = Path(__file__).resolve().parent
SETTINGS = HOME / "settings.json"
OWN_FILES = HOME / "Game files"


def load():
    try:
        return json.loads(SETTINGS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def has_files(content):
    return bool(content) and (Path(content) / "data" / "lovika").is_dir()


def game_folder():
    mods = edits.find_mods_folder()
    return str(mods.parents[3]) if mods else ""      # .../MinecraftDungeons/Dungeons/Content/Paks/~mods


class Setup:
    """One unpacking at a time. `ready` is called with (content, mods) when the files are there."""

    def __init__(self, ready):
        self.ready = ready
        self.lock = threading.Lock()
        self.state = {"working": False, "done": 0, "total": 0, "problem": None, "finished": False}

    def status(self):
        saved = load()
        gone = saved.get("content") and not has_files(saved["content"])
        problem = self.state["problem"] or (f"The unpacked game files are no longer in {saved['content']}. "
                                            "Unpack them again, or point to where they are now." if gone else None)
        game = saved.get("game") or game_folder()
        return dict(self.state, problem=problem, game=game, hasKey=bool(saved.get("key")),
                    into=saved.get("content") or str(OWN_FILES / "Dungeons" / "Content"))

    def start(self, game, key, into, have):
        """have: a folder already unpacked, which needs no key. Otherwise unpack `game` into `into`."""
        with self.lock:
            if self.state["working"]:
                return self.status()
            self.state = {"working": True, "done": 0, "total": 0, "problem": None, "finished": False}
        threading.Thread(target=self.work, args=(game.strip(), key.strip(), into.strip(), have.strip()),
                         daemon=True).start()
        return self.status()

    def work(self, game, key, into, have):
        try:
            saved = load()
            if game:
                saved["game"] = game
            if have:
                content = Path(have)
                if not has_files(content):
                    content = content / "Dungeons" / "Content"
                if not has_files(content):
                    raise ValueError(f"No unpacked game files in {have} (looked for data\\lovika).")
            else:
                if not game:
                    raise ValueError("Say where the game is installed.")
                key = key or saved.get("key", "")
                secret = unpack.parse_key(key)
                content = Path(into or OWN_FILES / "Dungeons" / "Content")
                unpack.unpack(unpack.find_paks(game), secret, content,
                              lambda done, total: self.state.update(done=done, total=total))
                saved["key"] = key
                if not has_files(content):
                    raise ValueError("Unpacked, but the level files are not there.")
            saved["content"] = str(content.resolve())
            SETTINGS.write_text(json.dumps(saved, indent=1), encoding="utf-8")
            mods = unpack.find_paks(saved["game"])[0].parent / "~mods" if saved.get("game") else edits.find_mods_folder()
            self.ready(content.resolve(), mods)
            self.state.update(working=False, finished=True)
        except Exception as e:                      # shown on the screen; never includes the key
            self.state.update(working=False, problem=str(e) or type(e).__name__)
