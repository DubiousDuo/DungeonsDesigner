"""Which Dungeons block stands for a Minecraft block.

The game's blocks are those of an old Bedrock Edition: a number and four bits of data. Three steps:
  1. kitblocks.json, the table of the Dungeons ModKit (MIT licence, by DokucraftSaga), knows the blocks both games have
     and which way each faces. In a world built for that kit, some Minecraft blocks stand for blocks only Dungeons has
     (lodestone is a kind of stone floor, white concrete is "custom 0"); `kit=True` reads them that way.
  2. Blocks the game doesn't have become the nearest one it does, by the tables here.
  3. Blocks no map of the game uses, or that the chosen block pictures don't show, are swapped as well.
"""
import json
import re
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).parent
NAMES = {int(number): name for number, name in
         json.loads((HERE / "blockids.json").read_text(encoding="utf-8"))["names"].items()}
NUMBERS = {name: number for number, name in NAMES.items()}
KIT = json.loads((HERE / "kitblocks.json").read_text(encoding="utf-8"))["blocks"]
OUT = "air"                                             # what a block that is left out becomes
WET = "water"

COLOURS = ("white", "orange", "magenta", "light_blue", "yellow", "lime", "pink", "gray", "light_gray", "cyan", "purple",
           "blue", "brown", "green", "red", "black")

# Blocks the kit's table uses to stand for something only Dungeons has. Read as themselves, they are looked up below.
STAND_INS = re.compile(
    r"blackstone|lodestone|ancient_debris|infested_|netherite|_concrete$|coral|nylium|honeycomb|wart_block|"
    r"^(crimson|warped)_|quartz_bricks|basalt|crying_obsidian|dried_kelp|nether_gold|sea_lantern|stripped_|"
    r"^(podzol|mycelium|petrified_oak_slab|stone_slab|smooth_quartz_slab|cut_sandstone_slab|smooth_sandstone_slab|"
    r"mossy_cobblestone_slab|prismarine_slab|prismarine_brick_slab|dark_prismarine_slab|red_nether_brick_slab)$")

# ---- blocks the game doesn't have: what they become ------------------------
LIKE = {}
for line in """
air: light barrier structure_void moving_piston piston_head nether_portal end_portal end_gateway conduit bell chain
air: iron_chain lightning_rod heavy_core turtle_egg sniffer_egg frogspawn decorated_pot cake dragon_egg grindstone
air: scaffolding pointed_dripstone glow_lichen sculk_vein hanging_roots spore_blossom tripwire tripwire_hook
air: weeping_vines weeping_vines_plant twisting_vines twisting_vines_plant cave_vines cave_vines_plant
air: pale_hanging_moss resin_clump end_rod creeper_head creeper_wall_head dragon_head dragon_wall_head candle_cake
air: amethyst_cluster large_amethyst_bud medium_amethyst_bud small_amethyst_bud sculk_sensor calibrated_sculk_sensor
air: chorus_plant chorus_flower lantern soul_lantern copper_lantern dried_ghast pink_petals wildflowers leaf_litter
air: item_frame glow_item_frame painting structure_block jigsaw
water: bubble_column kelp kelp_plant seagrass tall_seagrass sea_pickle
fire: soul_fire
torch:5: soul_torch copper_torch campfire soul_campfire
tallgrass:1: short_grass bush short_dry_grass tall_dry_grass crimson_roots warped_roots nether_sprouts firefly_bush
tallgrass:1: small_dripleaf big_dripleaf_stem mangrove_propagule attached_melon_stem attached_pumpkin_stem
tallgrass:2: sweet_berry_bush pitcher_crop potatoes beetroots bamboo_sapling
reeds: bamboo
red_flower:0: torchflower torchflower_crop crimson_fungus cactus_flower
red_flower:8: open_eyeblossom closed_eyeblossom
red_flower:2: wither_rose pitcher_plant
red_flower:1: warped_fungus
red_mushroom: nether_wart
deadbush: dead_bush
sapling:0: azalea flowering_azalea
sapling:2: cherry_sapling pale_oak_sapling
waterlily: big_dripleaf
vine:0: moss_carpet pale_moss_carpet
grass: moss_block pale_moss_block
dirt:1: rooted_dirt suspicious_dirt
sand: suspicious_sand
gravel: suspicious_gravel
soul_sand: soul_soil
stained_hardened_clay:7: mud muddy_mangrove_roots
log:3: mangrove_roots
hardened_clay: packed_mud
brick_block: mud_bricks
snow: powder_snow
ice: frosted_ice
packed_ice: blue_ice
glass: tinted_glass beacon
glowstone: sea_lantern shroomlight ochre_froglight verdant_froglight pearlescent_froglight
glowingobsidian: magma_block
obsidian: crying_obsidian respawn_anchor ender_chest sculk sculk_catalyst sculk_shrieker reinforced_deepslate
quartz_ore: nether_quartz_ore nether_gold_ore
coal_ore: deepslate_coal_ore
iron_ore: copper_ore deepslate_copper_ore deepslate_iron_ore raw_iron_block raw_copper_block
gold_ore: deepslate_gold_ore raw_gold_block
diamond_ore: deepslate_diamond_ore
emerald_ore: deepslate_emerald_ore
lapis_ore: deepslate_lapis_ore
redstone_ore: deepslate_redstone_ore
coal_block: netherite_block dried_kelp_block
stained_hardened_clay:7: ancient_debris
stained_hardened_clay:14: nether_wart_block crimson_nylium
stained_hardened_clay:9: warped_wart_block warped_nylium lodestone
wool:10: amethyst_block budding_amethyst
stained_hardened_clay:1: honey_block honeycomb_block resin_block resin_bricks chiseled_resin_bricks
wool:5: slime_block
sponge: wet_sponge
pumpkin: pumpkin
hay_block: target bee_nest beehive
planks:1: barrel composter loom lectern crafter
crafting_table: cartography_table fletching_table smithing_table
furnace: smoker blast_furnace
noteblock: jukebox
bookshelf: chiseled_bookshelf
iron_block: vault command_block chain_command_block repeating_command_block test_block
mob_spawner: trial_spawner
flower_pot: flower_pot
cauldron: water_cauldron lava_cauldron powder_snow_cauldron hopper
chest: trapped_chest copper_chest
sticky_piston: piston
wooden_slab:0: daylight_detector
log2:1: creaking_heart
quartz_block:3: bone_block calcite
""".strip().splitlines():
    target, _, listed = line.rpartition(": ")
    LIKE.update(dict.fromkeys(listed.split(), target))

# Stone and the like: a name's words -> its block, then the blocks (by their Minecraft names) its stairs, slabs and
# walls become. The first line that fits a name counts.
STONES = [(re.compile(words), *made) for words, *made in (
    (r"moss.*cobble", "mossy_cobblestone", "cobblestone", "cobblestone", "mossy_cobblestone"),
    (r"cobblestone", "cobblestone", "cobblestone", "cobblestone", "cobblestone"),
    (r"deepslate|basalt|slate", "stained_hardened_clay:9", "stone_brick", "stone_brick", "cobblestone"),
    (r"blackstone", "coal_block", "stone_brick", "stone_brick", "cobblestone"),
    (r"smooth_stone", "double_stone_slab:0", "stone_brick", "smooth_stone", "cobblestone"),
    (r"moss.*stone_brick", "stonebrick:1", "stone_brick", "stone_brick", "mossy_cobblestone"),
    (r"(?<!end_)(?<!black)stone_brick|tuff_brick", "stonebrick", "stone_brick", "stone_brick", "cobblestone"),
    (r"polished_granite", "stone:2", "brick", "brick", "cobblestone"),
    (r"granite", "stone:1", "brick", "brick", "cobblestone"),
    (r"polished_diorite", "stone:4", "quartz", "quartz", "cobblestone"),
    (r"diorite|calcite|marble", "stone:3", "quartz", "quartz", "cobblestone"),
    (r"polished_andesite|polished_tuff", "stone:6", "stone_brick", "smooth_stone", "cobblestone"),
    (r"andesite|tuff", "stone:5", "stone_brick", "smooth_stone", "cobblestone"),
    (r"dripstone", "stained_hardened_clay:8", "brick", "brick", "cobblestone"),
    (r"purpur", "stained_hardened_clay:10", "brick", "brick", "cobblestone"),
    (r"dark_prismarine", "stained_hardened_clay:13", "stone_brick", "stone_brick", "cobblestone"),
    (r"prismarine", "wool:9", "stone_brick", "stone_brick", "cobblestone"),
    (r"end_stone", "sandstone", "sandstone", "sandstone", "cobblestone"),
    (r"red_nether_brick", "stained_hardened_clay:14", "brick", "brick", "cobblestone"),
    (r"nether_brick", "nether_brick", "nether_brick", "nether_brick", "cobblestone"),
    (r"red_sand", "red_sandstone", "red_sandstone", "red_sandstone", "cobblestone"),
    (r"sandstone", "sandstone", "sandstone", "sandstone", "cobblestone"),
    (r"quartz", "quartz_block", "quartz", "quartz", "cobblestone"),
    (r"oxidized.*copper", "wool:9", "stone_brick", "stone_brick", "cobblestone"),
    (r"weathered.*copper", "stained_hardened_clay:5", "stone_brick", "stone_brick", "cobblestone"),
    (r"exposed.*copper", "stained_hardened_clay:8", "brick", "brick", "cobblestone"),
    (r"copper", "stained_hardened_clay:1", "acacia", "acacia", "cobblestone"),
    (r"mud|resin|brick|clay|terracotta", "brick_block", "brick", "brick", "cobblestone"),
    (r"stone|rock|cement|concrete|asphalt|limestone|ore$", "stone", "stone_brick", "smooth_stone", "cobblestone"),
)]
# Woods the game doesn't have, by the one that stands for them
WOODS = {"cherry": "birch", "pale_oak": "birch", "bamboo": "birch", "mangrove": "acacia", "crimson": "dark_oak",
         "warped": "dark_oak"}
OWN_WOODS = ("dark_oak", "oak", "spruce", "birch", "jungle", "acacia")
LEAVES = {"cherry": "wool:6", "pale_oak": "leaves:2", "mangrove": "leaves:3", "azalea": "leaves:0"}
# Shapes the kit's table has for some woods only: the number of the block that wood's one becomes, facing as the other
DOORS = {"oak": "wooden_door", "spruce": "spruce_door", "birch": "birch_door", "jungle": "jungle_door",
         "acacia": "jungle_door", "dark_oak": "dark_oak_door"}
GATES = {"oak": "spruce", "spruce": "spruce", "birch": "birch", "jungle": "acacia", "acacia": "acacia", "dark_oak": "spruce"}
SHAPES = ("wall_hanging_sign", "hanging_sign", "wall_sign", "sign", "fence_gate", "fence", "trapdoor", "door", "button",
          "pressure_plate", "stairs", "slab", "wall", "planks", "leaves", "log", "stem", "wood", "hyphae", "shelf")
SMALL = re.compile(r"flower|sprout|root|fung|vine|crop|lily|petal|bud|cluster|candle|lantern|torch|chain|rod|pot$|banner|"
                   r"head|skull|rail|wire|button|lever|pipe|cable|carpet|rug|sign|frame|lamp_post|portal|plate|shaft|cog|"
                   r"belt|panel|curtain|web|moss_layer|bars|rope|ladder|egg|bell|statue|plush")
LEAFY = re.compile(r"grass|fern|bush|plant|shrub|weed|reed|clover")

# ---- blocks no map of the game uses, or whose picture is missing: what stands for them ----
NEVER = set("""piston pistonArmCollision lit_furnace wooden_pressure_plate unlit_redstone_torch portal cake invisibleBedrock
monster_egg fence_gate nether_wart end_portal end_stone dragon_egg lit_redstone_lamp activator_rail double_stonefloor_slab
tripwire_hook tripWire beacon potatoes trapped_chest light_weighted_pressure_plate heavy_weighted_pressure_plate
daylight_detector hopper stained_glass_pane slime prismarine seaLantern daylight_detector_inverted jungle_fence_gate
dark_oak_fence_gate acacia_door chorus_flower purpur_block purpur_stairs end_rod end_gateway glazed_terracotta_purple
glazed_terracotta_white glazed_terracotta_orange glazed_terracotta_magenta chorus_plant stained_glass stone_gradient
beetroot glowingobsidian netherreactor info_update info_update2 movingBlock observer reserved6 stripped_birch_log
stripped_jungle_log stripped_acacia_log stripped_dark_oak_log lodestone crimson_nylium warped_nylium target
nether_gold_ore crying_obsidian quartz_bricks""".split())
INSTEAD = {                                             # "=": the data stays, since it says which way the block faces
    "piston": "sticky_piston:=", "lit_furnace": "furnace:=", "wooden_pressure_plate": "stone_pressure_plate",
    "unlit_redstone_torch": "redstone_torch:=", "monster_egg": "stonebrick", "fence_gate": "spruce_fence_gate:=",
    "jungle_fence_gate": "acacia_fence_gate:=", "dark_oak_fence_gate": "spruce_fence_gate:=", "end_stone": "sandstone",
    "lit_redstone_lamp": "glowstone", "activator_rail": "golden_rail:=", "double_stonefloor_slab": "stone:7",
    "beacon": "glass", "potatoes": "tallgrass:1", "beetroot": "tallgrass:1", "nether_wart": "red_mushroom",
    "trapped_chest": "chest:=", "light_weighted_pressure_plate": "stone_pressure_plate",
    "heavy_weighted_pressure_plate": "stone_pressure_plate", "daylight_detector": "wooden_slab",
    "daylight_detector_inverted": "wooden_slab", "hopper": "cauldron", "stained_glass_pane": "glass_pane",
    "slime": "wool:5", "prismarine": "wool:9", "seaLantern": "glowstone", "acacia_door": "jungle_door:=",
    "purpur_block": "stained_hardened_clay:10", "purpur_stairs": "brick_stairs:=", "stained_glass": "glass",
    "stone_gradient": "stone", "glowingobsidian": "netherrack", "observer": "stone:5", "lodestone": "stone:6",
    "stripped_oak_log": "log:=", "stripped_spruce_log": "log:=", "stripped_birch_log": "log:=",
    "stripped_jungle_log": "log:=", "stripped_acacia_log": "log2:=", "stripped_dark_oak_log": "log2:=",
    "crimson_nylium": "netherrack", "warped_nylium": "netherrack", "target": "hay_block", "nether_gold_ore": "quartz_ore",
    "crying_obsidian": "obsidian", "quartz_bricks": "quartz_block", "smooth_stone": "double_stone_slab:0",
    "basalt": "stained_hardened_clay:9", "polished_basalt": "stained_hardened_clay:9", "blackstone": "coal_block",
    "end_bricks": "sandstone", "red_nether_brick": "stained_hardened_clay:14", "bone_block": "quartz_block",
    "netherite_block": "coal_block", "ancient_debris": "stained_hardened_clay:7", "sponge": "wool:4"}
# Pictures that show something else than the block's name says, in a pack otherwise close to Minecraft
ODD = {"mooncorecaverns": {
    "sandstone": "double_stone_slab:1", "sandstone_stairs": "birch_stairs:=", "end_stone": "double_stone_slab:1",
    "red_sandstone": "stained_hardened_clay:1", "red_sandstone_stairs": "acacia_stairs:=", "stone_slab2": "wooden_slab:4=",
    "double_stone_slab2": "planks:4", "nether_brick": "planks:5", "nether_brick_stairs": "dark_oak_stairs:=",
    "nether_brick_fence": "fence:5", "wool:4": "stained_hardened_clay:4"}}


def _spelled(target):
    """"wool:3" as a number and its data; None for the data where it is to stay."""
    name, _, data = target.partition(":")
    return NUMBERS[name], None if data == "=" else int(data.rstrip("=") or 0)


def _kit(name, have):
    """The kit table's block for a Minecraft one that has at least these properties."""
    listed = KIT.get(name)
    if not listed:
        return None
    for number, data, need in listed:
        if all(have.get(key) == value for key, value in need.items()):
            return number, data
    # a property the table doesn't list, or a world that leaves one out: the entry that agrees most
    return tuple(max(listed, key=lambda one: sum(have.get(k) == v for k, v in one[2].items()))[:2])


def _swapped(number, target):
    return NUMBERS[target], number


# ---- Minecraft 1.13 and newer: blocks by name ------------------------------
def _wooden(shape, wood, have):
    """A wooden thing: its block, facing as the table says."""
    if shape in ("planks", "slab", "stairs", "fence", "leaves"):
        return _kit(f"{wood}_{shape}", have)
    if shape in ("log", "stem", "wood", "hyphae"):
        return _kit(f"{wood}_{'log' if shape in ('log', 'stem') else 'wood'}", have)
    if shape == "door":
        return _swapped(_kit("oak_door", have)[1], DOORS[wood])
    if shape == "fence_gate":
        return _kit(f"{GATES[wood]}_fence_gate", {**have, "in_wall": "false"})
    if shape == "trapdoor":
        return _kit("oak_trapdoor", have)
    if shape == "button":
        return _swapped(_kit("stone_button", have)[1], "wooden_button")
    if shape == "pressure_plate":
        return _kit("stone_pressure_plate", {"powered": "false"})
    if shape == "wall_sign":
        return _kit("oak_wall_sign", have)
    if shape == "sign":
        return _kit("oak_sign", have)
    if shape == "shelf":
        return NUMBERS["bookshelf"], 0
    return NUMBERS[OUT], 0                              # hanging signs


# Blocks whose low two bits of data say which way they face, where the kit's table has some of the four mixed up.
TURNED = {"cocoa", "carved_pumpkin", "anvil", "chipped_anvil", "damaged_anvil", "repeater", "comparator"}


def _put_right(name, have):
    """Where the kit's table does not fit a world that was not built for the kit, checked against the game's own maps. Or None."""
    if name in ("water", "lava"):                       # 8 and up: falling
        return (NUMBERS[name], int(have.get("level", 0))), True
    if name in TURNED and have.get("facing") in ("south", "west", "north", "east") and (found := _kit(name, have)):
        return (found[0], found[1] & ~3 | ("south", "west", "north", "east").index(have["facing"])), True
    # the game made an invisible block of the brown one, stem and all
    if name == "mushroom_stem":
        return _spelled("red_mushroom_block:10"), True
    if name == "brown_mushroom_block":
        return _spelled("planks:3"), False
    if name == "red_mushroom_block":                    # which of its sides are red: 1 to 9 like the keys of a phone, seen from above
        red = {side for side in ("north", "south", "east", "west", "up", "down") if str(have.get(side, "true")) == "true"}
        if len(red) == 6 or not red - {"down"}:
            return _spelled("red_mushroom_block:14" if red - {"down"} else "red_mushroom_block:0"), True
        column = 0 if "west" in red else 2 if "east" in red else 1
        row = 0 if "north" in red else 2 if "south" in red else 1
        return _spelled(f"red_mushroom_block:{1 + column + 3 * row}"), True
    if name in ("cornflower", "lily_of_the_valley"):    # the game has the first nine flowers only
        return _spelled({"cornflower": "red_flower:1", "lily_of_the_valley": "red_flower:6"}[name]), False
    return None


def _named(name, have, kit):
    """The Dungeons block for a Minecraft name, and whether it is the same block (True), one like it (False) or a guess
    because the name is unknown (None)."""
    space, _, name = name.rpartition(":")
    if not space and not kit and (better := _put_right(name, have)):
        return better
    if not space and (kit or not STAND_INS.search(name)):
        if found := _kit(name, have):
            return found, True
    if name in ("grass_path", "podzol", "mycelium", "iron_door", "redstone_lamp") and not space:
        same = {"grass_path": "grass_path", "podzol": "podzol", "mycelium": "mycelium"}
        if name in same:
            return _spelled(same[name]), True
        if name == "iron_door":
            return _swapped(_kit("oak_door", have)[1], "iron_door"), True
    if not space and name in LIKE:
        number, data = _spelled(LIKE[name])
        if name in ("smoker", "blast_furnace", "trapped_chest", "copper_chest", "piston"):
            data = _kit({"piston": "sticky_piston"}.get(name, "furnace" if "furn" in name or name == "smoker" else "chest"), have)[1]
        return (number, data), False
    # colours
    colour = next((c for c in sorted(COLOURS, key=len, reverse=True) if name.startswith(c + "_")), None)
    if colour:
        rest, at = name[len(colour) + 1:], COLOURS.index(colour)
        if rest in ("concrete", "concrete_powder", "shulker_box", "wool"):
            return (NUMBERS["wool"], at), False
        if rest in ("glazed_terracotta", "terracotta"):
            return (NUMBERS["stained_hardened_clay"], at), False
        if rest == "stained_glass":
            return (NUMBERS["glass"], 0), False
        if rest == "stained_glass_pane":
            return (NUMBERS["glass_pane"], 0), False
        if rest == "bed":
            return _kit("red_bed", {**have, "occupied": "false"}), False
        if rest in ("banner", "wall_banner", "candle", "candle_cake"):
            return (NUMBERS[OUT], 0), False
    if name == "shulker_box":
        return (NUMBERS["wool"], 10), False
    if name.startswith("potted_"):
        return (NUMBERS["flower_pot"], 0), False
    if name.endswith(("_wall_head", "_wall_skull")):
        return _kit("skeleton_wall_skull", have), False
    if name.endswith(("_head", "_skull")):
        return (NUMBERS["skull"], 1), False
    if name.endswith("_wall_torch"):
        return _kit("wall_torch", have), False
    if "coral" in name:                                 # they stand in water
        return (NUMBERS[WET], 0), False
    if name.startswith("infested_"):
        return _named(name[9:], have, False)[0], False
    if name.endswith(("golem_statue", "_bars")):
        return (NUMBERS["iron_bars" if name.endswith("bars") else OUT], 0), False
    # wood and stone in their shapes
    bare = name.removeprefix("waxed_").removeprefix("stripped_")
    shape = next((s for s in SHAPES if bare == s or bare.endswith("_" + s)), None)
    body = bare[:-len(shape)].rstrip("_") if shape else bare
    wood = next((w for w in (*WOODS, *OWN_WOODS) if body == w or body.endswith("_" + w) or body.startswith(w + "_")), None)
    known = not space and True
    if shape == "leaves":
        if "azalea" in body or wood in LEAVES:
            return _spelled(LEAVES.get(wood, "leaves:0")), False if known else None
        return _kit(f"{wood or 'oak'}_leaves", have), False if known else None
    if wood and (shape or "bamboo" in body or "mosaic" in body):
        return _wooden(shape or "planks", WOODS.get(wood, wood), have), False if known else None
    if bare in ("bamboo_block",):
        return _wooden("log", "birch", have), False
    stone = next((row for row in STONES if row[0].search(bare)), None)
    if shape in ("stairs", "slab", "wall"):
        _, _, stairs, slab, wall = stone or STONES[-1]
        found = _kit(f"{ {'stairs': stairs, 'slab': slab, 'wall': wall}[shape]}_{shape}", have)
        return found, False if known and stone else None
    if shape in ("log", "wood", "stem", "planks", "fence", "fence_gate", "door", "trapdoor", "button", "pressure_plate",
                 "wall_sign", "sign", "hanging_sign", "wall_hanging_sign", "hyphae", "shelf"):
        return _wooden(shape, "oak", have), False if known and "copper" in body else None      # copper doors and the like
    if stone:
        return _spelled(stone[1]), False if known else None
    if LEAFY.search(bare):
        return (NUMBERS["tallgrass"], 1), None
    if SMALL.search(bare):
        return (NUMBERS[OUT], 0), None
    if "glass" in bare:
        return (NUMBERS["glass_pane" if "pane" in bare else "glass"], 0), None
    if re.search(r"dirt|soil|mud|earth", bare):
        return (NUMBERS["dirt"], 0), None
    if "sand" in bare:
        return (NUMBERS["sand"], 0), None
    return (NUMBERS["stone"], 5), None


# ---- Minecraft 1.12 and older: blocks by number ----------------------------
FROM_EAST = {0: 0, 1: 5, 2: 4, 3: 3, 4: 2, 5: 1}        # buttons: Java's sides -> Bedrock's
TRAPDOOR = {0: 3, 1: 2, 2: 1, 3: 0}                     # trapdoors: north, south, west, east -> as stairs count
# Numbers that mean another block than in Dungeons. "=": the data stays
OLD = {34: "air", 36: "air", 95: "glass", 119: "air", 122: "air", 125: "double_wooden_slab:=", 126: "wooden_slab:=",
       130: "obsidian", 131: "air", 132: "air", 137: "iron_block", 138: "glass", 157: "activator_rail:=",
       158: "dropper:=", 160: "glass_pane", 165: "wool:5", 166: "air", 168: "wool:9", 169: "glowstone", 176: "air",
       177: "air", 188: "fence:1", 189: "fence:2", 190: "fence:3", 191: "fence:5", 192: "fence:4", 198: "air",
       199: "air", 200: "air", 201: "purpur_block", 202: "purpur_block", 203: "purpur_stairs:=", 204: "double_stone_slab2:1",
       205: "stone_slab2:1=", 206: "sandstone", 207: "tallgrass:1", 208: "grass_path", 209: "air", 210: "iron_block",
       211: "iron_block", 212: "ice", 213: "glowingobsidian", 214: "stained_hardened_clay:14",
       215: "stained_hardened_clay:14", 216: "quartz_block:3", 217: "air", 218: "observer", 255: "air"}


def _numbered(number, data):
    """The same for the numbers Minecraft used up to 1.12."""
    if number == 3 and data == 2:
        return (NUMBERS["podzol"], 0), True
    if number == 99:                                    # the brown mushroom: invisible in the game
        return _spelled("red_mushroom_block:10" if data in (10, 15) else "planks:3"), data in (10, 15)
    if number in OLD:
        to, value = _spelled(OLD[number])
        kept = OLD[number].endswith("=")
        return (to, data if value is None else value | data & 8 if kept else value), kept and number < 160
    if 219 <= number <= 234:                            # shulker boxes
        return (NUMBERS["wool"], number - 219), False
    if 235 <= number <= 250:                            # glazed terracotta
        return (NUMBERS["stained_hardened_clay"], number - 235), False
    if number in (251, 252):                            # concrete
        return (NUMBERS["wool"], data), False
    if number > 255 or number not in NAMES:
        return (NUMBERS["stone"], 5), None              # from a mod: the world's numbers don't say what it is
    if number in (43, 44):                              # quartz and nether brick are the other way round
        kind = {6: 7, 7: 6}.get(data & 7, data & 7)
        return (number, kind | data & 8 if number == 44 else kind), True
    if number in (77, 143):
        return (number, FROM_EAST.get(data & 7, 1)), True
    if number in (96, 167):
        return (number, TRAPDOOR[data & 3] | (4 if data & 8 else 0) | (8 if data & 4 else 0)), True
    if number in (18, 161):                             # the rest says whether they fall off
        return (number, data & 3 if number == 18 else data & 1), True
    if number == 155 and data in (3, 4):                # a pillar lying down
        return (number, {3: 6, 4: 10}[data]), True
    return (number, data), True


# ---- all of it -------------------------------------------------------------
class Blocks:
    """Turns Minecraft blocks into Dungeons blocks for one pack of block pictures."""

    def __init__(self, pack, pictured=None, kit=False):
        """pictured: the names of the blocks the pack has pictures for; None if that isn't to matter."""
        self.kit, self.pictured, self.odd = kit, pictured, {} if kit else ODD.get(pack.lower(), {})
        self.seen = {}

    def turn(self, state):
        """A Minecraft block, as mcread gives it -> (number, data, how): "same", "like", "unknown" or "out"."""
        name, have = state
        key = (name, have) if isinstance(have, int) else (name, *sorted(have.items()))
        if key not in self.seen:
            self.seen[key] = self._turn(name, have)
        return self.seen[key]

    def _turn(self, name, have):
        if name in (0, "air", "cave_air", "void_air"):
            return 0, 0, "same"
        (number, data), same = _numbered(name, have) if isinstance(have, int) else _named(name, have, self.kit)
        number, data = {8: 9, 10: 11}.get(number, number), data         # the game's maps have still water throughout
        if not (self.kit and same):
            for _ in range(4):
                called = NAMES[number]
                other = self.odd.get(f"{called}:{data}") or self.odd.get(called)
                if not other and (called in NEVER or self.pictured is not None and called not in self.pictured):
                    other = INSTEAD.get(called, OUT if number else None)
                if not other:
                    break
                number, value = _spelled(other)
                data = data if value is None else value | data & 8 if other.endswith("=") else value
                same = same and False
        if not number and not (isinstance(have, dict) and have.get("waterlogged") == "true"):
            return 0, 0, "out"
        if not number:
            number, data = NUMBERS[WET], 0
        return number, data, "same" if same else "unknown" if same is None else "like"


OLD_NAMES = {95: "stained glass", 119: "end portal", 122: "dragon egg", 130: "ender chest", 131: "tripwire hook",
             132: "tripwire", 137: "command block", 138: "beacon", 157: "activator rail", 158: "dropper",
             160: "stained glass pane", 165: "slime block", 166: "barrier", 168: "prismarine", 169: "sea lantern",
             176: "banner", 177: "wall banner", 198: "end rod", 199: "chorus plant", 200: "chorus flower",
             201: "purpur block", 202: "purpur pillar", 203: "purpur stairs", 204: "purpur slab", 205: "purpur slab",
             206: "end stone bricks", 207: "beetroots", 210: "command block", 211: "command block", 212: "frosted ice",
             213: "magma block", 214: "nether wart block", 215: "red nether bricks", 216: "bone block", 218: "observer",
             251: "concrete", 252: "concrete powder", 255: "structure block"}


def label(state):
    """A block's name for a list."""
    name, have = state
    if isinstance(have, int):
        known = OLD_NAMES.get(name) or ("shulker box" if 219 <= name <= 234 else "glazed terracotta" if 235 <= name <= 250
                                        else NAMES.get(name) if name < 256 else None)
        return known.replace("_", " ") if known else f"block number {name}"
    return name.replace("_", " ")


if __name__ == "__main__":
    # every name used above is a block of the game or of the kit's table
    for target in [*LIKE.values(), *INSTEAD.values(), *LEAVES.values(), *OLD.values(), *(row[1] for row in STONES),
                   *(t for odd in ODD.values() for t in odd.values())]:
        _spelled(target)
    for name in [*NEVER, *INSTEAD, *DOORS.values()]:
        assert name in NUMBERS, name
    for row in STONES:
        assert f"{row[2]}_stairs" in KIT and f"{row[3]}_slab" in KIT and f"{row[4]}_wall" in KIT, row[0].pattern
    plain, kit = Blocks("mooncorecaverns"), Blocks("squidcoast", kit=True)
    # in a world made for the kit every block of its table comes out as the table says (still water and lava apart)
    for name, listed in KIT.items():
        for number, data, need in listed:
            made = kit.turn((name, need))[:2]
            assert made in [(a, b) for a, b, n in listed if n == need] or number in (8, 9, 10, 11), (name, need, made)
    for state, want in (
            (("cherry_stairs", {"facing": "north", "half": "top", "shape": "straight"}), (135, 7)),
            (("oak_slab", {"type": "double"}), (157, 0)), (("dark_oak_fence_gate", {"facing": "west", "open": "true"}), (183, 5)),
            (("stone_slab", {"type": "top"}), (44, 8)), (("podzol", {"snowy": "false"}), (243, 0)),
            (("kelp", {"age": "3"}), (9, 0)), (("iron_door", {"half": "lower", "facing": "south", "open": "false"}), (71, 1)),
            (("chain", {"waterlogged": "true"}), (9, 0)), (("sandstone", {}), (43, 1)), ((44, 14), (44, 15)),
            ((126, 9), (158, 9)), ((251, 14), (35, 14)), ((77, 4), (77, 2)), ((96, 3), (96, 0)), ((0, 0), (0, 0))):
        assert plain.turn(state)[:2] == want, (state, plain.turn(state), want)
    print("ok")
