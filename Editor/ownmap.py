"""A map of its own: the edited level packed under a file name the game doesn't use, and a small script mod that has
the game ask for that name when the real mission is picked. The mission keeps its number, so its rewards, cinematic
and speech stay. The real level's file stays as it was. Needs UE4SS in the game.
"""
import json
import shutil
from pathlib import Path

PAK_PREFIX = "zz_Designer_"                 # each map of its own is a pak of its own: zz_Designer_<map>.pak
LEGACY_PAK = "zz_DesignerMap.pak"           # what every map was packed as before that; taken out when a map is built
MANIFEST = "Dungeons/Content/data/designer/"        # in the pak: <level>.json, which the Mod Manager reads to list the map
MOD_NAME = "DesignerMaps"
SCRIPT = Path(__file__).resolve().parent / "gamemod" / "main.lua"
LOVIKA = "Dungeons/Content/data/lovika"

# the game's mission numbers (its ELevelNames), for the missions that have a map of their own
MISSIONS = {
    "squidcoast": 1, "creeperwoods": 2, "pumpkinpastures": 3, "soggyswamp": 4, "mooncorecaverns": 5,
    "fieryforge": 6, "deserttemple": 7, "highblockhalls": 9, "obsidianpinnacle": 10, "cacticanyon": 11,
    "creepycrypt": 42, "soggycave": 43, "underhalls": 44, "archhaven": 45, "lowertemple": 46,
    "mooshroomisland": 47, "woodlandmansion": 48, "spidercave": 49, "dingyjungle": 50, "overgrowntemple": 51,
    "bamboobluff": 52, "frozenfjord": 53, "lonelyfortress": 54, "lostsettlement": 55, "crimsonforest": 92,
    "basaltdeltas": 93, "warpedforest": 94, "soulsandvalley": 95, "netherwastes": 96, "netherfortress": 97,
    "windsweptpeaks": 117, "galesanctum": 118, "endlessrampart": 119, "gauntletgales": 120, "coralrise": 133,
    "abyssalmonument": 134, "radiantravine": 135, "enderwilds": 145, "blightedcitadel": 146, "thestronghold": 147,
}


# A map made from nothing gets a mission number of its own, kept in its map.json. The game's list holds the real
# missions up to 161; our numbers go on from 200 (tested in game 2026-12-19; the list is one byte wide, so 254 is the last).
NEW_FIRST, NEW_LAST = 200, 254


def no_id(document, sky, music=None):
    """The level of a map made from nothing, the way the game takes it (tested in game 2026-12-19): NO "id" (the game
    refuses an id it doesn't know and sends the player back to camp), and the real level whose sky and light it
    borrows named at the top as "ambience-level-id". Without that name the level is dark and crashes on leaving.
    music: the level whose music plays. The game goes by the mission, and a number of our own has none."""
    out = {key: value for key, value in document.items() if key != "id"}
    out["ambience-level-id"] = sky
    if music:
        out["music-override"] = music
    return out


def pak_name(name):
    """The pak a map of its own is packed as."""
    return f"{PAK_PREFIX}{name}.pak"


def _listed(label, name):
    """A map's name as maps.txt can hold it: one line, no "|", and no "#" in front, which would make it a comment."""
    return " ".join(str(label).replace("|", " ").split()).lstrip("# ") or name


def manifest(name, label, number, trial=None, words=None):
    """The small file inside a map's pak that says what the map is, so the Mod Manager can list its diamond (and take
    it away when the pak is turned off): its name, the mission number it starts as, its level file, its words."""
    made = {"format": 1, "name": _listed(label, name), "number": number,
            "level": level_name(name)}
    if trial and number < NEW_FIRST:
        made["trial"] = "; ".join(f"{key}={value}" for key, value in trial.items()
                                  if not {";", "|"} & set(f"{key}{value}"))
    if number >= NEW_FIRST:
        made["words"] = {field: str((words or {}).get(field) or "") for field in ("name", "story_title", "story")}
    return json.dumps(made, indent=1).encode("utf-8")


def level_name(name):
    """The file name a map of its own is packed under."""
    return f"designer_{name}"


def level_path(name):
    return f"{LOVIKA}/levels/{level_name(name)}.json"


def repack(files, level_file, level, groups, packed_as, sky=None, music=None):
    """The files of a level's own map.

    files: what the ordinary build would pack for this level. level_file: where the level sits in the pak.
    level: its document. groups: {group name in lower case: where its file sits in the pak} of the changed ones.
    A changed group is packed under a new name, so the real mission goes on using the game's.
    packed_as: where the level goes in the new pak. sky: for a map made from nothing, the real level it borrows its sky from.
    music: the same for its music, if it has any.
    """
    own = {name: content for name, content in files.items() if name != level_file}
    listed = []
    for entry in level.get("object-groups", []):
        group = entry.lower().removesuffix("/objectgroup")
        inside = groups.get(group)
        if inside in own:
            root, new = inside.split("/")[4], "DM_" + group.replace("/", "_")
            own[f"{LOVIKA}/{root}/{new}/objectgroup.json"] = own.pop(inside)
            entry = f"{new}/objectgroup"
        listed.append(entry)
    document = {**level, "object-groups": listed}
    if sky:                                     # a map of the user's own
        document = no_id(document, sky, music)
    own[packed_as] = json.dumps(document, separators=(",", ":")).encode()
    return own


def script_folder(mods):
    """Where our script mod goes, beside UE4SS's others; None if the game has no UE4SS. mods: the ~mods folder."""
    win64 = Path(mods).parents[2] / "Binaries" / "Win64"
    for folder in (win64 / "ue4ss" / "Mods", win64 / "Mods"):
        if folder.is_dir():
            return folder / MOD_NAME
    return None


def install_script(folder, number, name, trial=None, level=None):
    """Put our script mod in `folder`. number: the mission number the map is started as. trial: {setting: value} for
    the map's reward and modifiers, if it has any (not for a number of our own: lending one there crashed the game).
    level: the level file name the mission is started as, if not the one of the map `name` (a map that stands in
    for a mission keeps that mission's own file name, so only its reward and modifiers need the script)."""
    if number >= NEW_FIRST:
        trial = None
    (folder / "Scripts").mkdir(parents=True, exist_ok=True)
    shown = folder / "trial.txt"
    if trial:
        shown.write_text("".join(f"{key}={value}\n" for key, value in trial.items()), encoding="utf-8")
    else:
        shown.unlink(missing_ok=True)
    shutil.copyfile(SCRIPT, folder / "Scripts" / "main.lua")
    (folder / "enabled.txt").write_text("", encoding="utf-8")
    (folder / "swap.txt").write_text(f"{number}={level or level_name(name)}\n", encoding="utf-8")


REALMS_NAME = "CustomRealms"
REALMS_SCRIPT = Path(__file__).resolve().parent / "gamemod" / "customrealms.lua"


def _realm_lines(folder, level):
    """The lines of CustomRealms' maps.txt that are not for this level file (level None: not for any of ours)."""
    try:
        text = (folder / "maps.txt").read_text(encoding="utf-8")
    except OSError:
        return []
    own = level_name("")
    return [line for line in text.splitlines()
            if line.strip() and (line.rsplit("|", 1)[-1].strip() != level if level else
                                 not line.rsplit("|", 1)[-1].strip().startswith(own))]


REALMS_MODE = "grid page real realm4 inside"       # what customrealms.lua reads from mode.txt (kept if the file exists)
REWARD_NAME = "RewardFix"
REWARD_DLL = Path(__file__).resolve().parent / "gamemod" / REWARD_NAME / "main.dll"


def install_rewardfix(mods):
    """The small dll that lets a map of our own pay a normal end-of-level reward (source: Native\\RewardFix). Without it a
    map with a number of its own finishes with no reward. It patches nothing on disk; it is loaded by UE4SS and, if the
    game was updated and its code differs, it switches itself off. mods: UE4SS's Mods folder. True if it is installed."""
    if not REWARD_DLL.is_file():
        return False
    folder = Path(mods) / REWARD_NAME
    (folder / "dlls").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(REWARD_DLL, folder / "dlls" / "main.dll")
    (folder / "enabled.txt").write_text("", encoding="utf-8")
    return True


def remove_rewardfix(mods):
    """Take the reward dll out; True if there was one. Raises PermissionError while the game has it loaded."""
    folder = Path(mods) / REWARD_NAME
    if not folder.is_dir():
        return False
    shutil.rmtree(folder)
    return True


def _has_new_maps(folder):
    """True if CustomRealms' maps.txt still lists a map with a number of its own (200 or more)."""
    try:
        lines = (folder / "maps.txt").read_text(encoding="utf-8").splitlines()
    except OSError:
        return False
    for line in lines:
        parts = [part.strip() for part in line.split("|")]
        if len(parts) >= 3 and parts[1].isdigit() and int(parts[1]) >= NEW_FIRST:
            return True
    return False


# True while gamemod/customrealms.lua is newer than the one confirmed in the game: a build then leaves a script that is
# already there alone. Set it to False once the new one has been tried, or people who update keep the old one.
SCRIPT_UNTRIED = True


def install_realms(mods, label, number, name, trial=None, words=None):
    """The Custom Realms tab (a script mod beside ours) and this map's line in its maps.txt.
    mods: UE4SS's Mods folder. label: what the tab shows for the map.
    trial: {setting: value} for its own reward and modifiers, used when it is started from the tab."""
    folder = Path(mods) / REALMS_NAME
    (folder / "Scripts").mkdir(parents=True, exist_ok=True)
    if not (SCRIPT_UNTRIED and (folder / "Scripts" / "main.lua").is_file()):
        shutil.copyfile(REALMS_SCRIPT, folder / "Scripts" / "main.lua")
    (folder / "enabled.txt").write_text("", encoding="utf-8")
    if not (folder / "mode.txt").exists():                  # how the maps are shown: a 4th realm on the map screen
        (folder / "mode.txt").write_text(REALMS_MODE + "\n", encoding="utf-8")
    own = f"{_listed(label, name)} | {number} | {level_name(name)}"
    if trial and number < NEW_FIRST:                                   # {setting: value}: this map's reward and modifiers
        own += " | " + "; ".join(f"{key}={value}" for key, value in trial.items()
                                 if not {";", "|"} & set(f"{key}{value}"))
    lines = _realm_lines(folder, level_name(name)) + [own]
    (folder / "maps.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    _write_words(folder, level_name(name), words if number >= NEW_FIRST else None)
    return install_rewardfix(mods) if number >= NEW_FIRST else False


def _write_words(folder, level, words):
    """texts.txt: the words a map of our own shows where the game would ask for a mission's name and story, one line
    "file|field|text". A map with a number of its own has no mission text in the game's files, so the mod answers
    for it. Other maps' lines stay; this map's are replaced (level None: every one of ours goes)."""
    lines = []
    try:
        lines = (folder / "texts.txt").read_text(encoding="utf-8").splitlines()
    except OSError:
        pass
    own = level_name("")
    lines = [line for line in lines if line.strip() and
             (line.partition("|")[0] != level if level else not line.startswith(own))]
    for field in ("name", "story_title", "story"):
        text = " ".join(str((words or {}).get(field) or "").replace("|", " ").split())
        if level and text:
            lines.append(f"{level}|{field}|{text}")
    (folder / "texts.txt").write_text("".join(line + "\n" for line in lines), encoding="utf-8")


def remove_realms(mods, name=None):
    """Take this map's line (name None: every line of ours) out of maps.txt. The tab's script stays, and with
    nothing listed it shows no tab. Lines other mods added are left alone."""
    folder = Path(mods) / REALMS_NAME
    if (folder / "maps.txt").is_file():
        lines = _realm_lines(folder, level_name(name) if name else None)
        (folder / "maps.txt").write_text("".join(line + "\n" for line in lines), encoding="utf-8")
        if (folder / "texts.txt").is_file():
            _write_words(folder, None if not name else level_name(name), None)
        if not _has_new_maps(folder):
            remove_rewardfix(mods)


def remove_script(folder):
    """Take our script mod out; True if there was one."""
    if not folder or not folder.is_dir():
        return False
    shutil.rmtree(folder)
    return True
