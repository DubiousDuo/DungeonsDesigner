"""A map of its own: the edited level packed under a mission the game has no level for, and a small script mod that
starts it when the real mission is picked. The real level's file stays as it was. Needs UE4SS in the game.
"""
import json
import shutil
from pathlib import Path

PAK_NAME = "zz_DesignerMap.pak"
MOD_NAME = "DesignerMaps"
SPARE, SPARE_NUMBER = "hm_hub", 159             # a mission with no level file of its own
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


def repack(files, level_file, level, groups):
    """The files of a level's own map.

    files: what the ordinary build would pack for this level. level_file: where the level sits in the pak.
    level: its document. groups: {group name in lower case: where its file sits in the pak} of the changed ones.
    A changed group is packed under a new name, so the real mission goes on using the game's.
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
    own[f"{LOVIKA}/levels/{SPARE}.json"] = json.dumps(document, separators=(",", ":")).encode()
    return own


def script_folder(mods):
    """Where our script mod goes, beside UE4SS's others; None if the game has no UE4SS. mods: the ~mods folder."""
    win64 = Path(mods).parents[2] / "Binaries" / "Win64"
    for folder in (win64 / "ue4ss" / "Mods", win64 / "Mods"):
        if folder.is_dir():
            return folder / MOD_NAME
    return None


def install_script(folder, mission):
    (folder / "Scripts").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(SCRIPT, folder / "Scripts" / "main.lua")
    (folder / "enabled.txt").write_text("", encoding="utf-8")
    (folder / "swap.txt").write_text(f"{MISSIONS[mission]}={SPARE_NUMBER}\n", encoding="utf-8")


def remove_script(folder):
    """Take our script mod out; True if there was one."""
    if not folder or not folder.is_dir():
        return False
    shutil.rmtree(folder)
    return True
