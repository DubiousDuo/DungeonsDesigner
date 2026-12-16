"""What a block is called, going by what it looks like.

The game's own names are Minecraft's slot names, and its texture packs paint other things into many of
those slots: at the camp "carpet", "custom_0" or "element_41" say nothing about what is drawn. So a block
is named after its pictures. The names below were written by looking at the camp's pack (Squid Coast's);
a picture that is the very same file in another pack keeps its name there.
"""
import hashlib
import re
from pathlib import Path

LOOKED_AT = "squidcoast"

# picture file -> what it shows. "top|side" for a block that has to be told apart by both.
# Pictures not listed show what their file name says.
SEEN = {
    "wool_colored_pink": "stone with a hole", "clay": "white rock in dirt",
    "custom_0": "mottled grass and dirt", "custom_1": "fine mossy cobblestone", "custom_2": "rubble in dirt",
    "custom_4": "large grey tiles", "custom_5": "speckled grey stone", "custom_6": "speckled pink stone",
    "custom_9": "dirt with pebbles and sprouts",
    "custom_3": "placeholder (red)", "custom_15": "placeholder (red)", "custom_12": "placeholder (green)",
    "custom_7": "placeholder (red and blue)", "custom_8": "placeholder (red and blue)",
    "custom_10": "placeholder (red and blue)", "custom_11": "placeholder (red and blue)",
    "custom_13": "placeholder (red and blue)", "custom_14": "placeholder (red and blue)",
    "end_stone": "placeholder (crossed box)", "missing_tile": "placeholder (update)",

    "brick": "plain brown clay", "nether_brick": "rough dirt", "slime": "pale grey stone",
    "soul_sand": "dark earth", "glowing_obsidian": "glowing red rock", "quartz_ore": "red striped rock",
    "bedrock": "brown bedrock", "stone_slab_side": "brown-grey stone", "stone_slab_top": "brown-grey stone",
    "planks_birch": "white stone", "waterlily": "grey lily pad",
    "quartz_block_bottom": "dark slate tiles", "quartz_block_side": "dark slate tiles",
    "quartz_block_chiseled": "white patterned stone", "quartz_block_lines": "grey carved pillar",

    "stone_granite": "cracked stone and dirt", "stone_granite_smooth": "weathered stone",
    "stone_diorite": "stone ledge, grey", "stone_diorite_smooth": "mossy stone carving",
    "stone_andesite": "worn stone tiles", "stone_andesite_smooth": "grey stone tiles",
    "stonefloor1": "dark stone ledge", "stonefloor2": "mossy dark stone ledge",
    "stonefloor3": "round cobbles in dirt", "stonefloor4": "large cobbles in dirt",
    "stonefloor5": "rubble in dirt", "stonefloor6": "boulders in dirt",
    "stonefloor7": "stones in dirt", "stonefloor8": "small stones in dirt",

    "grass_path_top|grass_path_side": "dirt path", "dirt_path_top|dirt_path_side": "rubble path",
    "stone_path_top|stone_path_side": "stone tile path", "skull_path_top|skull_path_side": "cobble path",
    "gravel_path_top|gravel_path_side": "broken stone path",

    "coal_block|stonebrick": "black-topped stone bricks",
    "coal_block|stonebrick_mossy": "black-topped mossy stone bricks",
    "coal_block|stonebrick_cracked": "black-topped cracked stone bricks",
    "coal_block|stonebrick_carved": "black-topped chiseled stone",

    "sandstone_normal": "green planks", "sandstone_top": "green planks",
    "sandstone_top|sandstone_carved": "green-topped carved sandstone",
    "sandstone_top|sandstone_smooth": "green-topped smooth sandstone",
    "red_sandstone_normal": "grass stripes", "red_sandstone_top": "plain grass",
    "red_sandstone_carved": "carved orange stone", "red_sandstone_smooth": "orange stone",
    "red_sandstone_top|red_sandstone_carved": "grass-topped carved orange stone",
    "red_sandstone_top|red_sandstone_smooth": "grass-topped orange stone",

    "hardened_clay": "terracotta",
    "hardened_clay_stained_white": "pale pink clay", "hardened_clay_stained_orange": "orange clay",
    "hardened_clay_stained_magenta": "speckled sand", "hardened_clay_stained_light_blue": "slate blue clay",
    "hardened_clay_stained_yellow": "ochre clay", "hardened_clay_stained_lime": "green and brown clay",
    "hardened_clay_stained_pink": "red and brown clay", "hardened_clay_stained_gray": "dark brown clay",
    "hardened_clay_stained_silver": "white stone, grass corner", "hardened_clay_stained_cyan": "white rounded stone",
    "hardened_clay_stained_purple": "white stone, red corner",
    "hardened_clay_stained_blue": "white stone, terracotta corner",
    "hardened_clay_stained_brown": "brown clay", "hardened_clay_stained_green": "green clay",
    "hardened_clay_stained_red": "crimson clay", "hardened_clay_stained_black": "pure black",

    "mushroom_block_inside": "pale speckled block", "mushroom_block_skin_stem": "white bark",
    "mushroom_block_skin_red": "red mushroom cap", "mycelium_top": "dark grass", "dirt_podzol_top": "sprouting dirt",
    "flower_rose": "red berry bush", "flower_houstonia": "small berry bush", "flower_oxeye_daisy": "tall berry bush",
    "flower_allium": "purple leaf bush", "flower_tulip_white": "grass tuft", "flower_dandelion": "tall grass tuft",
    "transparent": "invisible block",
}

# The slots the pack fills with its own stone, brick and moss, by their number.
ELEMENTS = [
    "pure black", "dark red bricks", "red bricks", "small red bricks", "smooth dark red", "dark red frame",
    "dark red slots", "dark red pillars", "dark red tiles", "cracked dark red tiles", "worn dark red tiles",
    "carved dark red", "rough dark red", "deep dark red", "pale sandy cobbles", "purple window tiles",
    "large purple bricks", "purple pillars", "purple slats", "carved purple stone", "ornate dark red",
    "mottled dark red", "purple mesh tiles", "purple tiles", "red-worn purple tiles", "red and purple mosaic",
    "dark red with purple stones", "plain purple-brown", "blue-grey pillars", "blue-grey slats",
    "half-buried dark stone", "very dark stone", "dark diamond carving", "cracked dark carving",
    "very dark carving", "dark framed stone", "dark gravel", "dark stone tiles", "broken dark tiles",
    "crumbled dark tiles", "dark checker stone", "terracotta square carving", "terracotta step carving",
    "terracotta arrow carving", "terracotta face carving", "white urn carving", "white pillar carving",
    "white square carving", "white U carving", "white inset square", "green square carving",
    "white bird carving", "white arch carving", "plain white stone", "mossy terracotta planks",
    "terracotta planks", "rocks in terracotta", "stone spikes on terracotta", "white rock and earth",
    "spotted white rock", "four dark red tiles", "worn four red tiles", "broken dark red tiles",
    "dark red slats", "red and grey bricks", "dark blue bricks", "small dark bricks", "teal speckled stone",
    "white stone column", "white stone tile", "worn green planks", "green and orange planks",
    "grooved white stone", "teal moss on red", "thinning teal moss", "patchy teal moss", "sparse teal moss",
    "trace of teal moss", "teal flecked red", "bright red moss", "thin red moss", "dark red rock",
    "darker red rock", "darkest red rock", "blue-grey rubble", "dark rubble", "blue-flecked rubble",
    "near-black rock", "broken blue-grey bricks", "broken dark bricks", "cracked blue-grey bricks",
    "blue-grey gravel", "dark face carving", "dark red cobbles", "sandy cobbles", "warm sandy cobbles",
    "teal-cornered white stone", "teal-topped white stone", "banded white stone", "terracotta bricks",
    "mossy brown stone", "teal and white stone",
]

COLOURS = {"silver": "light grey", "gray": "grey"}
RENAMED = {"unpowered_repeater": "repeater", "powered_repeater": "powered repeater",
           "unpowered_comparator": "comparator", "powered_comparator": "powered comparator"}
# made things, called what the game calls them
BY_CODE = ("bed", "chest", "trapped_chest", "furnace", "lit_furnace", "dispenser", "dropper", "piston",
           "sticky_piston", "crafting_table", "brewing_stand", "end_portal_frame", "enchanting_table", "cauldron",
           "hopper", "flower_pot", "cake", "pumpkin", "lit_pumpkin", "rail", "golden_rail", "detector_rail",
           "activator_rail", "lever", "daylight_detector", "stonecutter", "water", "lava", "cactus", "flowing_water",
           "flowing_lava", "redstone_wire", "redstone_torch", "unlit_redstone_torch", "redstone_lamp", "lit_redstone_lamp")


def plain(stem):
    """A name from a picture's file name, for the pictures that show what they are called."""
    if m := re.fullmatch(r"element_(\d+)_\w+?(?:_side)?", stem):
        n = int(m[1])
        return ELEMENTS[n] if n < len(ELEMENTS) else stem.replace("_", " ")
    if m := re.fullmatch(r"wool_colored_(\w+)", stem):
        return COLOURS.get(m[1], m[1].replace("_", " ")) + " wool"
    if m := re.fullmatch(r"planks_(\w+)", stem):
        return {"big_oak": "dark oak"}.get(m[1], m[1]) + " planks"
    if m := re.fullmatch(r"log_(\w+?)(?:_top)?", stem):
        return {"big_oak": "dark oak"}.get(m[1], m[1]) + " log"
    if m := re.fullmatch(r"door_(\w+)_(?:lower|upper)", stem):
        return {"wood": "oak"}.get(m[1], m[1].replace("_", " ")) + " door"
    if m := re.fullmatch(r"(flower|sapling|leaves|rail)_(\w+?)(?:_top)?", stem):
        kind = m[2].replace("_", " ")
        return kind if m[1] == "flower" else f"{kind} {m[1]}"
    if m := re.fullmatch(r"double_plant_(\w+?)_(bottom|top|front|back)", stem):
        kind = {"syringa": "lilac", "paeonia": "peony", "rose": "rose bush", "grass": "grass"}.get(m[1], m[1])
        return f"tall {kind}" + ("" if m[2] == "bottom" else " (top)")
    if m := re.fullmatch(r"stone_gradient_(\d+)", stem):
        return f"stone shade {int(m[1]) + 1}"
    if m := re.fullmatch(r"(\w+?)_stage_(\d+)", stem):
        return f"{m[1].replace('_', ' ')}, stage {int(m[2]) + 1}"
    return re.sub(r"_(side|top|front|normal|on)$", "", stem).replace("_", " ")


def shape_word(code, label):
    """What sort of thing the block is, to go after what it looks like."""
    if code == "carpet":
        return "carpet" if label.endswith("wool") else "layer"
    if "slab" in code:
        return "" if "double" in code else "slab"
    for part, word in (("fence_gate", "gate"), ("fence", "fence"), ("stairs", "stairs"), ("wall", "wall"),
                       ("pressure_plate", "pressure plate"), ("button", "button"), ("trapdoor", "trapdoor"),
                       ("door", "door"), ("pane", "pane")):
        if part in code and not (part == "wall" and code != "cobblestone_wall"):
            return word
    return ""


class Namer:
    def __init__(self, packs):
        self.packs = Path(packs)
        self.digests = {}       # picture path -> digest
        self.known = None       # digest -> name, for the pictures named above

    def digest(self, path):
        if path not in self.digests:
            file = self.packs / path
            self.digests[path] = hashlib.md5(file.read_bytes()).hexdigest() if file.is_file() else None
        return self.digests[path]

    def seen(self, path):
        """The written name of the picture at "path" (pack/images/blocks/x.png), or None."""
        if self.known is None:
            folder = self.packs / LOOKED_AT / "images" / "blocks"
            self.known = {}
            for file in sorted(folder.glob("*.png")) if folder.is_dir() else []:
                name = SEEN.get(file.stem) or (plain(file.stem) if file.stem.startswith("element_") else None)
                if name:
                    self.known.setdefault(self.digest(f"{LOOKED_AT}/images/blocks/{file.name}"), name)
        return self.known.get(self.digest(path))

    def label(self, code, faces):
        """The name to show for a block with the game's name "code" and these [top, bottom, side] pictures."""
        if code in RENAMED:
            return RENAMED[code]
        if code in BY_CODE:
            return code.replace("_", " ")
        if not faces or not faces[2]:
            return None
        stem = lambda path: Path(path).stem if path else ""
        top, side = stem(faces[0]), stem(faces[2])
        pair = SEEN.get(f"{top}|{side}")
        if pair and faces[0].startswith(f"{LOOKED_AT}/"):
            name = pair
        else:
            name = self.seen(faces[2]) or plain(side)
        word = shape_word(code or "", name)
        return name if not word or name.endswith(word) else f"{name} {word}"
