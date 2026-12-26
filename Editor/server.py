"""Cell viewer and editor: a small local web server over your extracted game files.

Standard library only. It never writes to the game's own files: what you move is kept in a project file, and
"Build mod" packs it as a .pak of its own. It listens on this PC only (127.0.0.1).
"""
import argparse
import base64
import json
import re
import struct
import sys
import tempfile
import threading
import time
import webbrowser
import zipfile
import zlib
from array import array
from http.client import HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
FALLBACK_PACK = "squidcoast"
MINECRAFT_PACK = "mooncorecaverns"      # its block pictures are the closest to plain Minecraft's (compared by colour)
MOST_CHANGES = 128 << 20                # bytes of one request with a map's changed blocks
MOST_BUILDING = 256 << 20               # bytes of a schematic or structure file


def load_json(path):
    return edits.parse_json(Path(path).read_text(encoding="utf-8-sig", errors="replace"))


sys.path.insert(0, str(Path(__file__).resolve().parent))     # works with python -I too
import bigworld  # noqa: E402
import chests  # noqa: E402
import edits  # noqa: E402
import firstrun  # noqa: E402
import layout  # noqa: E402
import finders
import fixes  # noqa: E402
import guide
import objects
import ownmap
import maplook
import mcblocks
import mcmap
import mcread
import mymaps
import myregions
import reach
import missions  # noqa: E402
import mobmodels  # noqa: E402
import myprefabs
import placed  # noqa: E402
import hud  # noqa: E402
import importmap  # noqa: E402
import travel  # noqa: E402
import props  # noqa: E402
import lighting
import models  # noqa: E402
import blocknames  # noqa: E402
from home import HOME  # noqa: E402
DEFAULT_CONTENT = HOME.parent / "Exports" / "BMS" / "Dungeons" / "Content"

# Blocks drawn in a shape of their own, and which of them have a front.
OWN_SHAPES = {"bed": "bed", "chest": "chest", "trapped_chest": "chest", "ender_chest": "chest",
              "end_portal_frame": "portal", "enchanting_table": "table", "stonecutter": "cutter",
              "daylight_detector": "detector", "daylight_detector_inverted": "detector", "cake": "cake",
              "brewing_stand": "brewing", "cauldron": "cauldron", "hopper": "hopper", "flower_pot": "flowerpot",
              "cactus": "cactus"}
FACING_FOUR = ("chest", "trapped_chest", "ender_chest", "furnace", "lit_furnace")
FACING_SIX = ("dispenser", "dropper", "observer", "piston", "sticky_piston")
FACING_PUMPKIN = ("pumpkin", "lit_pumpkin", "carved_pumpkin")
DOOR_WOODS = {"wooden_door": 0, "spruce_door": 1, "birch_door": 2, "jungle_door": 3, "acacia_door": 4,
              "dark_oak_door": 5, "iron_door": 6}

def made_piece(name, piece):
    """A devkit-made piece as an object group lists it: air, with empty map layers."""
    sx, sy, sz = piece["size"]
    empty = lambda length: base64.b64encode(zlib.compress(bytes(length), 9)).decode()
    planes = {key: empty(sx * sz) for key in ("height-plane", "region-plane", "region-y-plane", "walkable-plane")}
    return {"id": name, "size": [sx, sy, sz], "y": piece["y"], "pos": [0, 0, 0], "is-leaky": False,
            "locked": False, "tags": "", "blocks": empty(sx * sy * sz + (sx * sy * sz + 1) // 2), **planes}


def sent(raw):
    """Bytes for the page, which unpacks them in inflate(). They only travel inside this PC, so just the large ones
    are worth packing: "=" in front means they are sent as they are."""
    if len(raw) < 1 << 16:
        return "=" + base64.b64encode(raw).decode()
    return base64.b64encode(zlib.compress(raw, 1)).decode()


class Game:
    def __init__(self, content, project=None, mods=None):
        self.content = content
        self.project = edits.Project(project or HOME / "Projects" / "mod.json")
        self.mods = mods                        # the game's ~mods folder, if there is one
        self.builds = self.project.path.parent.parent / "Builds"
        self.edit_lock = threading.Lock()
        self.opened = {}                        # "group/tile" -> the page that opened it last: only that one may save it
        self.imports_dir = self.project.path.parent / "Imported"
        self.brought = {file.lower(): label for label, one in importmap.imports(self.imports_dir).items()
                        for file in one["files"]}       # files that came with an imported map -> its label
        self.lovika = content / "data" / "lovika"
        self.packs = content / "data" / "resourcepacks"
        self.namer = blocknames.Namer(self.packs)
        self.names = {int(k): v for k, v in load_json(HERE / "blockids.json")["names"].items()}
        self.problems = []
        self.top_stage = {}     # shop name -> highest upgrade stage the game's code names
        if (HERE / "stagekeys.json").is_file():
            for key in load_json(HERE / "stagekeys.json")["keys"]:
                if m := re.fullmatch(r"(.+)_lvl(\d+)", key):
                    self.top_stage[m[1]] = max(int(m[2]), self.top_stage.get(m[1], 0))
        self.groups = {}        # group name -> objectgroup.json path
        self.cache = {}         # path -> parsed JSON
        self.catalogues = {}    # (group, tile) -> pieces that can be added to it
        self.block_lists = {}   # texture pack -> the blocks that can be placed
        self.object_lists = {}  # (group, tile) -> the objects in its map's file
        self.prop_lists = {}    # (group, tile) -> the props in its shops' maps
        self.library = models.Library(content)
        self.library_lock = threading.Lock()     # the package reader is not thread safe
        threading.Thread(target=self.library.index, daemon=True).start()       # ready before the first map is asked for
        self.pack_tables = {}
        for root in (self.lovika / "objectgroups", self.lovika / "objectgroup"):
            for path in sorted(root.rglob("objectgroup.json")) if root.is_dir() else []:
                self.groups[path.parent.relative_to(root).as_posix()] = path
        self.group_pack = self.find_group_packs()
        self.maps_dir = self.project.path.parent / "Maps"
        self.worlds = bigworld.Worlds(self)     # whole Minecraft worlds, opened chunk by chunk
        self.mine = {}          # maps made from nothing: group -> the name it was given
        for home in sorted(self.maps_dir.glob("my_*")) if self.maps_dir.is_dir() else []:
            try:
                self.add_map(home)
            except Exception as e:
                self.problems.append(f"{home.name}: {e}")

    def add_map(self, home):
        myregions.adopt(home)
        name = load_json(home / "map.json")["name"]
        self.group_pack[home.name] = load_json(home / "level.json")["resource-packs"][0].lower()
        self.groups[home.name] = home / "objectgroup.json"
        self.mine[home.name] = name

    def new_map(self, name, size=mymaps.SIZE):
        with self.edit_lock:
            try:
                home = mymaps.create(self.maps_dir, name, size, {key.partition("/")[0] for key in self.project.tiles})
            except ValueError as error:
                return {"problem": str(error)}
            self.add_map(home)
        return {"group": home.name, "id": home.name}

    def minecraft_packs(self):
        """The packs of block pictures a map can use, as the game's levels spell them; the one most like Minecraft first."""
        found = [name for low, name in self.pack_spelled.items() if (self.packs / low / "blocks.json").is_file()]
        return sorted(found, key=lambda name: (name.lower() != MINECRAFT_PACK, name.lower()))

    def from_minecraft(self, name, boxes, kit=False, pack=None, source="", **area):
        """A new map of the user's own out of Minecraft blocks (see mcmap.make for `area`)."""
        pack = next((p for p in self.minecraft_packs() if p.lower() == str(pack or "").lower()),
                    mymaps.PACK if kit else self.minecraft_packs()[0])
        table = self.pack_table(pack.lower())[1]
        pictured = None if kit else {n for i, n in mcblocks.NAMES.items() if n in table}
        made = mcmap.make(boxes, mcblocks.Blocks(pack, pictured, kit), "", **area)
        with self.edit_lock:
            home = mymaps.keep(self.maps_dir, name, made["tile"], made["regions"], pack,
                               {"minecraft": {"from": source, "at": made["origin"], "kit": kit}},
                               {key.partition("/")[0] for key in self.project.tiles})
            self.add_map(home)
        return {"group": home.name, "id": home.name, "size": made["tile"]["size"], "origin": made["origin"],
                "notes": made["notes"], "changed": made["changed"], "reach": made["reach"], "pack": pack}

    def number_of(self, group):
        """The mission number of a map of the user's own: the one it was given before, else the lowest of ours that no
        other map has. It is kept in the map's map.json so it never changes."""
        home = self.maps_dir / group
        info = load_json(home / "map.json")
        have = info.get("number")
        if isinstance(have, int) and ownmap.NEW_FIRST <= have <= ownmap.NEW_LAST:
            return have
        number = self.free_number(group)
        info["number"] = number
        fresh = home / "map.tmp"
        fresh.write_text(json.dumps(info, indent=2), encoding="utf-8")
        edits.swap_in(fresh, home / "map.json")
        return number

    def free_number(self, group=None):
        """The lowest mission number of ours that no map of the user's own (but `group`) and no imported one has."""
        taken = {load_json(self.maps_dir / other / "map.json").get("number") for other in self.mine if other != group}
        for one in importmap.imports(self.imports_dir).values():
            taken.update(one["numbers"].values())
        number = next((n for n in range(ownmap.NEW_FIRST, ownmap.NEW_LAST + 1) if n not in taken), None)
        if number is None:
            raise ValueError(f"Custom Realms is full: it holds {ownmap.NEW_LAST - ownmap.NEW_FIRST + 1} maps")
        return number

    def sky_of(self, group):
        """The real level whose sky and light a map of the user's own borrows: its choice, else what its level file
        already names, else the default. Always one of the game's levels."""
        home = self.maps_dir / group
        for found in (load_json(home / "map.json").get("sky"),
                      str(load_json(home / "level.json").get("ambience-level-id") or "")):
            if str(found or "").lower() in ownmap.MISSIONS:
                return str(found).lower()
        return mymaps.DEFAULT_SKY

    def music_of(self, group):
        """The real level whose music a map of the user's own plays, or None."""
        found = str(load_json(self.maps_dir / group / "map.json").get("music") or "").lower()
        return found if found in ownmap.MISSIONS else None

    def look(self, group, words=None, picture=None, trial=None):
        """How a map of the user's own looks in the game: its words and loading picture. Given `words`, keep them;
        given `picture` ({"dxt": the picture's blocks in base64, "preview": a small jpeg as a data address}, or
        {"clear": true}), keep that."""
        if group not in self.mine:
            return {"problem": "only your own maps have a name, story and picture"}
        home = self.maps_dir / group
        with self.edit_lock:
            info = load_json(home / "map.json")
            if words is not None:
                for field, (_, longest) in maplook.FIELDS.items():
                    info[field] = maplook.clean(words.get(field), longest)
                info["name"] = info["name"] or self.mine[group]     # a map always has a name
                if str(words.get("sky", "")).lower() in ownmap.MISSIONS:
                    info["sky"] = str(words["sky"]).lower()
                if "music" in words:
                    info.pop("music", None)
                    if str(words["music"]).lower() in ownmap.MISSIONS:
                        info["music"] = str(words["music"]).lower()
                fresh = home / "map.tmp"
                fresh.write_text(json.dumps(info, indent=2), encoding="utf-8")
                edits.swap_in(fresh, home / "map.json")
                self.mine[group] = info["name"]
            if trial is not None:
                try:
                    info["trial"] = maplook.clean_trial(trial)
                except (ValueError, TypeError) as error:
                    return {"problem": f"reward and modifiers: {error}"}
                fresh = home / "map.tmp"
                fresh.write_text(json.dumps(info, indent=2), encoding="utf-8")
                edits.swap_in(fresh, home / "map.json")
            if picture is not None:
                for extra in ("picture.dxt1", "picture.jpg"):
                    (home / extra).unlink(missing_ok=True)
                if not picture.get("clear"):
                    try:
                        pixels = maplook.from_base64(picture.get("dxt", ""))
                        head, _, shown = str(picture.get("preview", "")).partition(",")
                        preview = base64.b64decode(shown, validate=True)
                    except ValueError as error:
                        return {"problem": f"that picture can't be used ({error})"}
                    if head != "data:image/jpeg;base64" or not 0 < len(preview) < 1 << 20:
                        return {"problem": "that picture's preview can't be used"}
                    (home / "picture.dxt1").write_bytes(pixels)
                    (home / "picture.jpg").write_bytes(preview)
            shown = home / "picture.jpg"
            out = {field: info.get(field, "") for field in maplook.FIELDS}
            out["name"] = info["name"]
            out["sky"] = self.sky_of(group)
            out["music"] = self.music_of(group) or ""
            out["skies"] = sorted(ownmap.MISSIONS)
            out["trial"] = info.get("trial", {})
            out["picture"] = ("data:image/jpeg;base64," + base64.b64encode(shown.read_bytes()).decode()
                              if shown.is_file() else None)
        return {"look": out}

    def regions(self, group, made=None):
        """The regions made for a map of the user's own; given a list, keep that first."""
        if group not in self.mine:
            return {"problem": "regions only work on your own maps"}
        home, types = self.maps_dir / group, missions.mob_types(self)
        if made is not None:
            size = self.read(self.groups[group])["objects"][0]["size"]
            try:
                with self.edit_lock:
                    myregions.save(home, myregions.clean(made, size, types))
            except (ValueError, KeyError, TypeError, AttributeError) as error:
                return {"problem": str(error)}
        return {"regions": myregions.load(home), "types": types, "looks": myregions.looks(),
                "bursts": [{"key": key, "name": burst[0]} for key, burst in myregions.BURSTS.items()]}

    def check(self, group, tile_id, what, jump):
        """Rooms, narrow spots, ways out and so on of a map of the user's own, as it is now: see finders.check."""
        if group not in self.mine:
            return {"problem": "this only works on your own maps"}
        original, things = self.original(group, tile_id)
        moved, copies = self.project.moves(group, tile_id, things), self.project.copies(group, tile_id, things)
        if edits.check(original, things, moved, copies):
            moved, copies = {}, {}
        tile = edits.set_blocks(edits.apply(original, things, moved, copies, 1), self.project.blocks(group, tile_id), self.names.get, 1)
        return finders.check(tile, myregions.load(self.maps_dir / group), self.names.get, what, max(0, min(8, int(jump))))

    def look_models(self, assets):
        """The models of gates, levers and the like, to show them where they are placed: {blueprint: its parts, or
        None for one the game does not have}."""
        known, out = myregions.blueprints(), {}
        for asset in set(assets) & known:
            parts = placed.blueprint(self.library, asset, self.library_lock)
            out[asset] = self.model_list(None, None, {}, {}, parts) if parts else None
        return {"models": out}

    def imported(self, path):
        """The import a game file came with, or None."""
        return (self.brought.get(path.relative_to(self.content).as_posix().lower())
                if self.brought and path.is_relative_to(self.content) else None)

    def levels(self):
        """Every level file: the game's own first, so that an imported one never speaks for a game map."""
        return sorted((self.lovika / "levels").glob("*.json"), key=lambda path: (bool(self.imported(path)), path))

    def import_list(self):
        return {"imports": [{"label": label, "from": one["from"],
                             "levels": [Path(f).stem for f in one["files"] if f.lower().startswith(importmap.LEVELS)]}
                            for label, one in importmap.imports(self.imports_dir).items()]}

    def level_path(self, name):
        """A level's file: the game's, or that of a map of the user's own."""
        if name in self.mine:
            return self.maps_dir / name / "level.json"
        found = next((p for p in (self.lovika / "levels").glob("*.json") if p.stem.lower() == name.lower()), None)
        return found or self.lovika / "levels" / f"{name}.json"

    def inside_pak(self, path):
        """Where a level or tile file goes in a mod."""
        if not path.is_relative_to(self.maps_dir):
            return "Dungeons/Content/" + path.relative_to(self.content).as_posix()
        group = path.parent.name
        return f"{ownmap.LOVIKA}/" + (f"objectgroups/{group}/objectgroup.json" if path.name == "objectgroup.json"
                                      else f"levels/{group}.json")

    def find_group_packs(self):
        """A level lists both its object groups and its texture pack."""
        found, self.pack_spelled = {}, {}
        for level in self.levels():
            try:
                doc = self.cache[level] = load_json(level)
                pack = doc["resource-packs"][0].lower()
                self.pack_spelled.setdefault(pack, doc["resource-packs"][0])
                for group in doc.get("object-groups", []):
                    found.setdefault(group.lower().removesuffix("/objectgroup"), pack)
            except Exception as e:
                self.problems.append(f"{level.name}: {e}")
        return found

    def read(self, path):
        if path not in self.cache:
            document = load_json(path)
            made = [made_piece(name, piece) for name, piece in models.MADE.items()
                    if self.groups.get(piece["group"]) == path]
            if made:
                document = {**document, "objects": document["objects"] + made}
            self.cache[path] = document
        return self.cache[path]

    def tile_list(self):
        out = []
        for group, path in sorted(self.groups.items(), key=lambda kv: kv[0] not in self.mine):   # own maps first
            try:
                for tile in self.read(path)["objects"]:
                    out.append({"group": group, "id": tile["id"], "size": tile.get("size"),
                                **({"name": self.mine[group]} if group in self.mine else {}),
                                **({"imported": label} if (label := self.imported(path)) else {})})
            except Exception as e:
                self.problems.append(f"{group}: {e}")
        return {"tiles": out, "problems": self.problems, "damaged": self.project.damaged}

    def pack_table(self, pack):
        if pack == bigworld.LOOK and pack not in self.pack_tables:      # one pack with some of its pictures out of others
            mix = load_json(HERE / "worldpictures.json")
            root, blocks, terrain, resources = self.pack_table(mix["base"])
            resources = {**resources, **{key: "../" + path for key, path in mix["pictures"].items()}}
            self.pack_tables[pack] = (root, {**blocks, **mix["blocks"]}, terrain, resources)
        if pack not in self.pack_tables:
            root = self.packs / pack
            if not (root / "blocks.json").is_file():
                root = self.packs / FALLBACK_PACK
            terrain = load_json(root / "images" / "terrain_texture.json")["texture_data"]
            resources = load_json(root / "resources.json")["resources"]["textures"]
            self.pack_tables[pack] = (root, load_json(root / "blocks.json"), terrain, resources)
        return self.pack_tables[pack]

    def texture(self, pack, key, data):
        """texture key + data value -> file path inside the pack, or None."""
        root, _, terrain, resources = self.pack_table(pack)
        entry = terrain.get(key, {}).get("textures", key)
        if isinstance(entry, list):
            index = next((i for i in (data, data & 7, data & 3) if i < len(entry)), 0)
            entry = entry[index]
        if isinstance(entry, dict):
            entry = entry.get("path", "")
        rel = resources.get(entry, entry)
        if not isinstance(rel, str):
            return None
        for candidate in (rel, rel + ".png", f"images/blocks/{key}.png"):
            if (root / candidate).is_file():
                return f"{root.name}/{candidate}"
        return None

    def describe(self, pack, block, data):
        info = self.shaped(pack, block, data)
        # Paths stand 15/16 high: their side pictures leave the top row empty.
        if info["shape"] == "cube" and "_path_side" in str((info["faces"] or [None] * 3)[2]):
            info["shape"] = "path"
        info["label"] = self.namer.label(info["name"], info["faces"])
        if info["name"] == "cocoa":
            info["label"] = ("cocoa (young)", "cocoa (growing)", "cocoa (ripe)", "cocoa")[data >> 2 & 3]
        if info["name"] == "anvil":
            info["label"] = ("anvil", "chipped anvil", "damaged anvil", "anvil")[data >> 2 & 3]
        return info

    def shaped(self, pack, block, data):
        name = self.names.get(block)
        entry = self.pack_table(pack)[1].get(name) if name else None
        info = {"id": block, "data": data, "name": name, "shape": "cube", "faces": None}
        if not entry:
            return info
        shape = str(entry.get("blockshape", "block"))
        same = {"stairs": "stairs", "fence": "fence", "fence_gate": "gate", "wall": "wall", "iron_fence": "pane",
                "torch": "torch", "ladder": "ladder", "door": "door", "vine": "vine", "lever": "lever",
                "water": "liquid", "invisible": "none", "cross_texture": "cross", "double_plant_poly": "cross",
                "web": "cross", "anvil": "anvil", "rows": "cross", "stem": "cross", "tripwire": "flat",
                "lilypad": "flat", "red_dust": "flat"}
        if "trapdoor" in name:
            info["shape"] = "trapdoor"
        elif "slab" in name and "double" not in name:
            info["shape"] = "slab"
        elif name == "snow_layer":
            info["shape"] = "snow"
        elif name == "carpet":
            info["shape"] = "flat"
        elif name.startswith(("log", "stripped_")) or name == "hay_block":
            info["shape"] = "log"
        elif name in ("fire", "soul_fire"):
            info["shape"] = "fire"
        elif name == "cocoa":
            info["shape"] = "cocoa"
        elif name == "redstone_wire":
            info["shape"] = "wire"
        elif name in OWN_SHAPES:
            info["shape"] = OWN_SHAPES[name]
        elif name.endswith("_button"):
            info["shape"] = "button"
        elif name.endswith("pressure_plate"):
            info["shape"] = "plate"
        elif name.endswith("rail"):
            info["shape"] = "rail"
        elif "repeater" in name:
            info["shape"] = "repeater"
        elif "comparator" in name:
            info["shape"] = "comparator"
        else:
            info["shape"] = same.get(shape, "cube")
        if name in FACING_FOUR:
            info["facing"] = "four"
        elif name in FACING_SIX:
            info["facing"] = "six"
        elif name in FACING_PUMPKIN:
            info["facing"] = "pumpkin"
        # For shaped blocks some of the data is which way they face, not which material they are.
        kind = info["shape"]
        if kind == "slab":
            variant = data & 7
        elif kind == "log":
            variant = data & 3
        elif kind == "anvil":
            variant = data >> 2
        elif kind == "cocoa":
            variant = data >> 2 & 3                     # how ripe
        elif kind in ("wire", "fire"):
            variant = 0                                 # the data is the signal's strength, or the fire's age
        elif kind == "rail" and name != "rail":
            variant = data >> 3 & 1                     # powered or not
        elif kind == "door":
            variant = DOOR_WOODS.get(name, 0)           # the block's number says which wood, not the data
        elif kind == "bed":
            variant = data >> 3 & 1                     # the foot or the head
        elif kind in ("repeater", "comparator"):
            variant = int(name.startswith("powered"))
        elif info.get("facing") or kind in ("stairs", "torch", "ladder", "trapdoor", "gate", "button", "plate",
                                            "chest", "rail", "vine", "lever"):
            variant = 0
        else:
            variant = data
        textures = entry.get("textures")
        if textures:
            sides = textures if isinstance(textures, dict) else {}
            default = textures if isinstance(textures, str) else sides.get("side") or sides.get("north")
            picture = lambda key, at=variant: self.texture(pack, key, at) if key else None
            faces = [sides.get("up", default), sides.get("down", default), sides.get("side", default)]
            info["faces"] = [picture(key) for key in faces]
            if kind == "chest":
                info["front"] = picture(sides.get("south"))
            elif name in ("furnace", "lit_furnace"):
                info["front"] = picture(sides.get("east" if name == "lit_furnace" else "south"))
            elif name in ("dispenser", "dropper"):
                info["front"] = picture(sides.get("east"))
            elif info.get("facing") == "pumpkin":
                info["front"] = picture(sides.get("south"), int(name == "lit_pumpkin"))
            elif name in ("piston", "sticky_piston"):
                head = picture((entry.get("carried_textures") or {}).get("up"))
                info["faces"][0] = info["front"] = head or info["faces"][0]
                info["turnsSides"] = True               # the sides lie along the way it pushes
            elif name == "crafting_table":
                info["faces"][2] = picture(sides.get("east"))
                info["front"] = picture(sides.get("north"))
            elif kind == "bed":
                info["faces"][2] = picture(sides.get("east"))
                info["front"] = picture(sides.get("north" if variant else "south"))      # the end of this half
            elif kind == "wire":
                info["faces"] = [picture("redstone_dust_cross"), picture("redstone_dust_line"), picture("redstone_dust_cross")]
            elif kind == "fire":
                info["faces"] = [picture(default, 0), picture(default, 1), picture(default, 0)]
            elif name == "enchanting_table":
                root = self.pack_table(pack)[0]
                if (root / "images/entity/enchanting_table_book.png").is_file():
                    info["book"] = f"{root.name}/images/entity/enchanting_table_book.png"
            elif name == "lever":
                info["front"] = picture(sides.get("east"))                                # its stone foot
            elif name == "rail":
                info["faces"] = [picture(sides.get("side"))] * 3
                info["front"] = picture(sides.get("up"))                                  # the corner
        if textures and name in ("leaves", "leaves2"):
            # The low data says which tree. Higher numbers pick the flat "fast graphics" leaves in the pack's
            # list, but the game draws every bush with holes in it, and with sprays of leaves jutting out.
            species = data & (3 if name == "leaves" else 1)
            side = self.texture(pack, name, species)
            top = self.texture(pack, "leaves_top", data & 7) if name == "leaves" else None
            top = top or side                          # most packs have no picture of their own for the top
            info["faces"] = [top, side, side]
            if side:
                stem = side[:-4] if side.endswith(".png") else side
                root = self.pack_table(pack)[0].parent
                info["outer"] = next((f"{stem}{end}.png" for end in ("_outer", "_opaque_outer")
                                      if (root / f"{stem}{end}.png").is_file()), None)
            if pack == bigworld.LOOK:                  # the bush can be another pack's: the list says which sprays go with it
                info["outer"] = self.texture(pack, "leaves_carried" + name[6:], species) or info["outer"]
        if info["shape"] == "liquid" and name and "water" in name:
            # the moving surface: a strip of square frames
            if (self.pack_table(pack)[0] / "images" / "water_still.png").is_file():
                info["strip"] = f"{self.pack_table(pack)[0].name}/images/water_still.png"
        if textures and shape == "double_plant_poly":
            # Low data says which plant; adding 8 marks the top half. Each half has its own picture.
            plant, top = data & 7, data & 8
            main = self.texture(pack, textures["up" if top else "down"], plant)
            info["faces"] = [main, main, main]
            if top and plant == 0:      # the sunflower's head is a separate flat face on its top half
                info["faces"][:2] = [self.texture(pack, textures["side"], n) for n in (0, 1)]
                info["flower"] = True
        return info

    def block_catalogue(self, group, tile_id):
        """Every kind of block with pictures in this map's texture pack, each material of it once."""
        return self.blocks_of(self.group_pack.get(group.lower(), FALLBACK_PACK))

    def blocks_of(self, pack):
        if pack not in self.block_lists:
            out, known = [], self.pack_table(pack)[1]
            for number, name in sorted(self.names.items(), key=lambda pair: pair[1]):
                if not number or name not in known or name.startswith("flowing_"):
                    continue
                seen = set()
                for data in range(16):
                    try:
                        info = self.describe(pack, number, data)
                    except Exception:
                        continue
                    faces = info["faces"]
                    if name == "anvil" and data >= 12:  # there are only three states of wear
                        break
                    if info["shape"] == "none" or not faces or not all(faces):
                        break
                    looks = (*faces, info.get("front"))
                    if looks in seen:                   # the same material, only facing another way
                        continue
                    seen.add(looks)
                    turns = [edits.placed_data(name, data)]
                    for _ in range(3):
                        turns.append(edits.turn_value(name, turns[-1]))
                    out.append({**info, "data": turns[0], "turns": turns})
                    if info["shape"] == "rail" and name != "rail":
                        out[-1]["other"] = self.describe(pack, number, 8)          # how it looks powered
                    if info["shape"] == "bed":          # one bed: its head is placed along with its foot
                        out[-1]["other"] = self.describe(pack, number, 8)
                        break
            self.block_lists[pack] = out
        return self.block_lists[pack]

    def put_blocks(self, group, tile_id, blocks):
        """Save the single blocks changed in a tile. The viewer has drawn them already."""
        for key, value in blocks.items():
            if not re.fullmatch(r"\d+,\d+,\d+", key) or len(value) != 2 or not all(isinstance(v, int) for v in value):
                return {"problem": "that is not a block"}
        with self.edit_lock:
            self.project.put_blocks(group, tile_id, blocks)
        return {"saved": len(blocks)}

    def level_for(self, group, tile_id):
        """The level file that places this tile's prefabs: (name, document) or None."""
        if group in self.mine:
            return group, self.read(self.level_path(group))
        best, score = None, 0
        for path in self.levels():
            if best and self.imported(path):            # a game map goes by the game's level
                break
            try:
                doc = self.read(path)
                uses = {g.lower().removesuffix("/objectgroup") for g in doc.get("object-groups", [])}
            except Exception:
                continue        # already reported by find_group_packs
            if group.lower() not in uses:
                continue
            points = 1 + 2 * any(t.get("id") == tile_id for t in doc.get("tiles", [])) + (path.stem.lower() == group.lower())
            if points > score:
                best, score = (path.stem, doc), points
        return best

    def levels_using(self, group):
        """Every level file that uses this group of tiles, the one named for it and the plain ones first."""
        if group in self.mine:
            return [(group, self.read(self.level_path(group)))]
        found = []
        for path in sorted((self.lovika / "levels").glob("*.json"),
                           key=lambda p: (bool(self.imported(p)), p.stem.lower() != group.lower(),
                                          p.stem.lower().startswith("hm_"), p.stem.lower())):
            try:
                doc = self.read(path)
                if group.lower() in {g.lower().removesuffix("/objectgroup") for g in doc.get("object-groups", [])}:
                    found.append((path.stem, doc))
            except Exception:
                continue        # already reported by find_group_packs
        return found

    def prefabs(self, group, tile_id, tile):
        """For each marked prop area, the pieces the level may put there, locked version first."""
        found = self.level_for(group, tile_id)
        if not found:
            return []
        level = found[1]
        rules = {p["id"]: p for p in level.get("props", [])}
        pieces = {}
        by_lower = {name.lower(): name for name in self.groups}
        for used in level.get("object-groups", []):
            name = by_lower.get(used.lower().removesuffix("/objectgroup"))
            if name:
                for piece in self.read(self.groups[name])["objects"]:
                    pieces.setdefault(piece["id"], piece)
        areas = []
        for region in tile.get("regions", []):
            if region.get("type") != "prop-area":
                continue
            for prop_group in level.get("prop-groups", []):
                patterns = [p.split(".") for p in prop_group.get("on-regions", [])]
                if not any(p[-1] == region["name"] and (len(p) < 2 or p[-2] in ("*", tile_id)) for p in patterns):
                    continue
                variants = []
                for order, entry in enumerate(prop_group.get("props", [])):
                    piece_id = entry if isinstance(entry, str) else entry.get("id")
                    piece = pieces.get(piece_id)
                    if not piece:
                        continue
                    keys = rules.get(piece_id, {}).get("unlock-keys", [])
                    locked = bool(keys) and keys[0].startswith("not ")
                    variants.append((not locked, order, piece, keys))
                if variants:
                    areas.append({"name": prop_group["id"], "pos": region["pos"], "size": region["size"],
                                  "region": next(i for i, r in enumerate(tile["regions"]) if r is region),
                                  "variants": [(piece, keys) for _, _, piece, keys in sorted(variants, key=lambda v: v[:2])]})
        return areas

    @staticmethod
    def decode(tile):
        """A tile's block numbers (native-order array) and half-byte data."""
        sx, sy, sz = tile["size"]
        n = sx * sy * sz
        raw = zlib.decompress(base64.b64decode(tile["blocks"]))
        if len(raw) == n * 2 + (n + 1) // 2:          # 2-byte big-endian numbers
            ids = array("H", raw[: n * 2])
            if sys.byteorder == "little":
                ids.byteswap()
            data = raw[n * 2:]
        elif len(raw) == n + (n + 1) // 2:            # 1-byte numbers
            ids = array("H", list(raw[:n]))
            data = raw[n:]
        else:
            raise ValueError(f"unknown block layout: {len(raw)} bytes for {n} blocks")
        return ids, data

    def model_list(self, piece, group, animations, systems, parts=None, chests=None):
        """The placed 3D objects of a tile or prefab, packed for the viewer."""
        def packed(kind, values):
            data = array(kind, values)
            if sys.byteorder == "big":
                data.byteswap()
            return sent(data.tobytes())
        out = []
        with self.library_lock:
            parts = self.library.scene(piece, group) if parts is None else parts
            if chests is not None:
                chests += placed.labels(parts)
            for part in parts:
                if part["effect"] == "light":
                    out.append({"actor": part.get("actor"), "name": part["name"], "effect": "light", "light": part["light"], "motion": None})
                    continue
                if part["effect"] == "particles":
                    systems.setdefault(part["system"], self.library.systems[part["system"]])
                    out.append({"actor": part.get("actor"), "name": part["name"], "effect": "particles", "system": part["system"],
                                "place": part["place"], "motion": None})
                    continue
                # sky and fog sheets are hundreds of blocks wide and would hide the map
                if any(max(part["positions"][i::3]) - min(part["positions"][i::3]) > 100 for i in range(3)):
                    continue
                motion = part["motion"]
                if motion:
                    key = motion["animation"]
                    if key not in animations:
                        found = self.library.animations[key]
                        animations[key] = {**found, "matrices": packed("f", found["matrices"])}
                    motion = {"animation": key, "once": motion["once"], "place": motion["place"],
                              "positions": packed("f", motion["positions"]),
                              "bones": sent(motion["bones"]), "weights": sent(motion["weights"])}
                out.append({"actor": part.get("actor"), "copy": part.get("copy"), "name": part["name"], "texture": part["texture"], "glow": part["glow"], "motion": motion,
                            "effect": part["effect"], "shine": part.get("shine"), "flow": part.get("flow"),
                            "frames": part["frames"], "positions": packed("f", part["positions"]),
                            "uvs": packed("f", part["uvs"]), "indices": packed("I", part["indices"])})
        return out

    # ---- editing ----------------------------------------------------------
    def piece_at(self, key):
        """(group, piece, quarter turns) for a "piece:<group>/<id>" or "...#<turns>" key, or None."""
        name, _, turn = key.removeprefix("piece:").partition("#")
        group, _, piece_id = name.rpartition("/")
        if group not in self.groups or turn not in ("", "1", "2", "3"):
            return None
        return next(((group, o, int(turn or 0)) for o in self.read(self.groups[group])["objects"]
                     if o["id"] == piece_id), None)

    def turned(self, piece, turn):
        return edits.turned(piece, turn, self.names.get)

    def source(self, found):
        """What piece_at found, as the source of things added to a tile."""
        group, piece, turn = found
        return edits.piece_source(group, self.turned(piece, turn), turn)

    def original(self, group, tile_id, wanted=()):
        """A tile as the game has it, everything in it that can be moved, and the sources of added things.

        The sources are the pieces from other maps that the project, or "wanted", puts in this tile.
        """
        tile = next(t for t in self.read(self.groups[group])["objects"] if t["id"] == tile_id)
        try:
            areas = self.prefabs(group, tile_id, tile)
        except Exception:
            areas = []
        things = edits.movables(tile, areas)
        if (group, tile_id) not in self.object_lists:
            sky = self.sky(group, tile_id)                       # takes the library's lock itself
            layers = [look.get("layer") for look in (sky, sky and sky["night"]) if look and look.get("layer")]
            with self.library_lock:
                self.object_lists[group, tile_id] = objects.things(self.library, group, tile_id, dict.fromkeys(layers))
        things.update(self.object_lists[group, tile_id])
        if (group, tile_id) not in self.prop_lists:           # what stands about inside each shop
            with self.library_lock:
                self.prop_lists[group, tile_id] = props.things(self.library, group, areas)
        things.update(self.prop_lists[group, tile_id])
        saved = self.project.tiles.get(f"{group}/{tile_id}", {})
        for key in {*wanted, *(entry.get("of") for entry in saved.values())}:
            if key and key.startswith("piece:") and (found := self.piece_at(key)):
                things[key] = self.source(found)
        return tile, things

    def catalogue(self, group, tile_id):
        """The pieces from other maps that can be added to a tile.

        They are pieces some level puts in a marked area, under a name nothing else has, from a group whose
        other names don't clash with what this tile's level already places.
        """
        if (group, tile_id) not in self.catalogues:
            out, found = [], self.level_for(group, tile_id)
            if found:
                level = found[1]
                named = lambda prop_group: (e if isinstance(e, str) else e.get("id")
                                            for e in prop_group.get("props", []))
                owners, used = {}, set()
                for name, path in self.groups.items():
                    if name != group and self.imported(path):       # nobody else's map has an imported one's pieces
                        continue
                    try:
                        for piece in self.read(path)["objects"]:
                            owners.setdefault(piece["id"], []).append((name, piece))
                    except Exception:
                        continue
                for path in self.levels():
                    if self.imported(path):
                        break
                    try:
                        for prop_group in self.read(path).get("prop-groups", []):
                            used.update(named(prop_group))
                    except Exception:
                        continue
                mine = {p["id"] for p in level.get("props", [])} | {t.get("id") for t in level.get("tiles", [])}
                for prop_group in level.get("prop-groups", []):
                    mine.update(named(prop_group))
                listed = {g.lower().removesuffix("/objectgroup") for g in level.get("object-groups", [])}
                clashing = {name for piece_id in mine for name, _ in owners.get(piece_id, [])
                            if name.lower() not in listed}
                size = next(t for t in self.read(self.groups[group])["objects"] if t["id"] == tile_id)["size"]
                # blocks take the textures of the level they are in, so a piece can look unlike it does at home
                pack = self.group_pack.get(group.lower(), FALLBACK_PACK)
                made = set(models.MADE) if (group, tile_id) == fixes.CAMP else set()
                for piece_id in sorted((used - set(models.MADE) | made) - mine - {None}, key=str.lower):
                    if len(owners.get(piece_id, [])) != 1:
                        continue
                    name, piece = owners[piece_id][0]
                    if name not in clashing and all(piece["size"][i] <= size[i] for i in range(3)):
                        out.append({"key": f"piece:{name}/{piece_id}", "id": piece_id, "group": name,
                                    "size": piece["size"],
                                    "repainted": piece_id not in models.MADE
                                    and self.group_pack.get(name.lower(), FALLBACK_PACK) != pack})
            self.catalogues[group, tile_id] = out
        return self.catalogues[group, tile_id]

    def pack_blocks(self, source, used):
        """A tile's or piece's blocks for the viewer. Adds the kinds of block in it to "used"."""
        ids, data = self.decode(source)
        used.update(kind for kind in set(zip(ids, edits.unpack_values(data, len(ids)))) if kind[0])
        empty = not any(ids)
        if sys.byteorder == "big":
            ids.byteswap()
        return {"ids": sent(ids.tobytes()), "data": sent(data), "empty": empty}        # little-endian

    def sky(self, group, tile_id):
        pack = self.group_pack.get(group.lower(), FALLBACK_PACK)
        with self.library_lock:
            return lighting.level(self.library, [group, self.pack_table(pack)[0].name, tile_id])

    def variant(self, group, piece, keys, sky, used, animations, systems):
        """A piece, its blocks and the objects in it, packed for the viewer."""
        def layered(lights):                # the objects that only stand there under these lights
            layer = lights and lights.get("layer")
            return self.model_list(piece["id"] + layer, group, animations, systems) if layer else []
        stage = re.fullmatch(r"(.+)_lvl(\d+)", keys[0]) if len(keys) == 1 else None
        unused = bool(stage) and int(stage[2]) > self.top_stage.get(stage[1], int(stage[2]))
        return {"id": piece["id"], "keys": keys, "size": piece["size"], "unused": unused, "lift": piece.get("y", 0),
                "models": self.model_list(piece["id"], group, animations, systems), "dayModels": layered(sky),
                "nightModels": layered(sky and sky["night"]), **self.pack_blocks(piece, used)}

    def piece_area(self, sky, found, used, animations, systems):
        """A piece from another map as an area of its own, lit as the tile it is added to."""
        group, piece, turn = found
        shown = self.variant(group, self.turned(piece, turn), [], sky, used, animations, systems)
        return {"name": piece["id"], "group": group, "variants": [{**shown, "turn": turn}]}

    def piece(self, group, tile_id, key):
        """Everything the viewer needs to draw a piece from another map inside this tile."""
        found = self.piece_at(key)
        if not found:
            return {"problem": "that piece doesn't exist"}
        pack = self.group_pack.get(group.lower(), FALLBACK_PACK)
        used, animations, systems = set(), {}, {}
        area = self.piece_area(self.sky(group, tile_id), found, used, animations, systems)
        return {"area": area, "palette": [self.describe(pack, block, value) for block, value in sorted(used)],
                "animations": animations, "particles": systems}

    def edit(self, group, tile_id, moves, copies=None, add=None, near=None, turn=None, keep=True, face=None, edited=None):
        """Save these as all the changes to the tile, and return what the viewer has to redraw.

        "add" asks for one more of something: a shop or an added thing (at the nearest free spot to it), or
        a piece from another map (on the ground, at the nearest free spot to "near", which is [x, z]).
        "turn" turns an added piece, and every other copy of it, a quarter clockwise where it stands.
        "face" is a copy that was turned in the hand: the other copies of its piece turn to match it.
        "keep": save them. Without it this only says what the tile would look like.
        """
        with self.edit_lock:
            if edited is None:
                edited = self.project.blocks(group, tile_id)
            copies = dict(copies or {})
            wanted = [copy.get("of", "") for copy in copies.values()] + ([add] if add else [])
            original, things = self.original(group, tile_id, wanted)
            moves = {key: to for key, to in moves.items() if key not in things or to != things[key]["pos"]}
            problem = (self.turn_pieces(original, things, moves, copies, face, follow=True) if face
                       else edits.check(original, things, moves, copies))
            added = None
            if turn and not problem:
                problem = self.turn_pieces(original, things, moves, copies, turn)
            if add and not problem:
                of = copies[add]["of"] if add in copies else add
                if of not in things or things[of]["kind"] not in edits.ADDABLE:
                    return {"problem": "only a shop, chest or piece can be added"}
                if add not in copies and things[of]["kind"] == "piece":     # face the way the others do
                    base = of.partition("#")[0]
                    of = next((c["of"] for c in copies.values() if c["of"].partition("#")[0] == base), of)
                start = None                                    # a shop's copy goes beside the shop
                if add in copies:
                    start = copies[add]["pos"]
                elif things[of]["kind"] == "piece":
                    start = self.landing(original, things[of], near)
                spot = edits.free_spot(original, things, moves, copies, of, start)
                if not spot:
                    return {"problem": "there is no room for it here"}
                added = f"copy:{1 + max((int(key.split(':')[1]) for key in copies), default=0)}"
                copies[added] = {"of": of, "pos": spot}
                kind = things[of]["kind"]
                source, mount = (copies[add]["of"], add) if add in copies else (of, None)
                if kind == "object":                                 # and what stands on it
                    for rider in things[source].get("riders", []):
                        step = [spot[i] - things[source]["pos"][i] for i in range(3)]
                        there = [things[rider]["pos"][i] + step[i] for i in range(3)]
                        number = 1 + max(int(key.split(":")[1]) for key in copies)
                        copies[f"copy:{number}"] = {"of": rider, "pos": there, "on": added}
                problem = edits.check(original, things, moves, copies)
            if problem:
                return {"problem": problem}
            tile = edits.set_blocks(edits.apply(original, things, moves, copies, level=1), edited, self.names.get, level=1)
            if keep:
                self.project.set(group, tile_id, things, moves, copies, edited)
            tile = edits.spotted(tile, self.project.spots(group, tile_id))     # keep their names on screen
        ids, data = self.decode(tile)
        if sys.byteorder == "big":
            ids.byteswap()
        return {"ids": base64.b64encode(zlib.compress(ids.tobytes(), 1)).decode(),
                "data": base64.b64encode(zlib.compress(data, 1)).decode(),
                "regions": tile.get("regions", []), "doors": tile.get("doors", []), "moved": moves,
                "copies": copies, "movable": edits.with_copies(things, copies), "added": added, "edited": edited}

    def turn_pieces(self, tile, things, moves, copies, key, follow=False):
        """Turn every copy of the piece that "key" is. Changes "copies" and "things"; why it can't be, or None.

        With "follow", "key" has been turned already and stays put; the others turn to face the way it does.
        """
        of = copies.get(key, {}).get("of")
        if of not in things or things[of]["kind"] != "piece":
            return "only a piece from another map can be turned"
        base, _, now = of.partition("#")
        quarters = (int(now or 0) + (not follow)) % 4
        new = f"{base}#{quarters}" if quarters else base
        things[new] = self.source(self.piece_at(new))
        width, _, depth = things[new]["size"]
        mine = {name: copy for name, copy in copies.items() if copy["of"].partition("#")[0] == base
                and not (follow and (name == key or copy["of"] == new))}
        others = {name: copy for name, copy in copies.items() if name not in mine}
        for name, copy in mine.items():
            x, y, z = copy["pos"]
            was_width, _, was_depth = things[copy["of"]]["size"]
            # about its middle (int() so that four turns bring it back), or the nearest spot where it fits
            middle = [x + int((was_width - width) / 2), y, z + int((was_depth - depth) / 2)]
            spot = edits.free_spot(tile, things, moves, others, new, middle)
            if not spot:
                return "there is no room to turn it here"
            others[name] = {"of": new, "pos": spot}
        copies.update(others)
        return edits.check(tile, things, moves, copies)

    @staticmethod
    def landing(tile, source, near):
        """Where a piece from another map first goes: centred on "near", standing on the ground there."""
        (sx, sy, sz), (px, py, pz) = tile["size"], source["size"]
        x, z = near if near else (sx / 2, sz / 2)
        x, z = min(sx - px, max(0, round(x - px / 2))), min(sz - pz, max(0, round(z - pz / 2)))
        lift = -source["offset"][1]
        level = edits.ground_level(tile, x, z, px, pz)
        level = level if level is not None else sy // 2
        return [x, min(sy - py + lift, max(lift, level)), z]

    def build(self, own=None, door=None, replace=False, brought=None, keep_id=True):
        """Pack every edited level file into one mod, and put a copy in the game's ~mods folder.

        Given a level's name as `own`, pack only that level, as a map of its own beside the real one, or with
        `replace` in the place of the mission named by `door`. Given an import's label as `brought`, pack that import
        with its changes (see pack_import).
        """
        if own in self.mine and not myregions.has_start(self.maps_dir / own):
            return {"problem": "this map has no Player start. Add one with Make Region"}
        if own in self.mine and not myregions.has_door(self.maps_dir / own):
            return {"problem": "this map has no Exit door. Add one with Make Region, in the opening of a wall"}
        with self.edit_lock:
            files, count, left_out = {}, 0, set()
            source, uses, changed = None, None, {}      # for a map of its own
            crowded = False
            if own:
                source = self.level_path(own)
                uses = {g.lower().removesuffix("/objectgroup") for g in self.read(source).get("object-groups", [])}
            levels = {}                                 # level file -> its document with the copies added

            def packed(path, document):
                inside = self.inside_pak(path)
                files[inside] = json.dumps(document, separators=(",", ":")).encode()

            for name, path in self.groups.items():
                wanted = [key.rsplit("/", 1)[1] for key in self.project.tiles if key.rsplit("/", 1)[0] == name]
                if name == own and name in self.mine:       # a map of the user's own is packed even untouched
                    wanted = [tile["id"] for tile in self.read(path)["objects"]]
                if not wanted or (own and name.lower() not in uses) or (name in self.mine and name != own):
                    continue
                if self.imported(path) != brought:          # someone else's map: it never goes into a mod of yours
                    if self.imported(path):
                        left_out.add(self.imported(path))
                    continue
                document = dict(self.read(path))
                document["objects"] = list(document["objects"])
                for number, tile in enumerate(document["objects"]):
                    if tile["id"] not in wanted:
                        continue
                    original, things = self.original(name, tile["id"])
                    moves = self.project.moves(name, tile["id"], things)
                    copies = self.project.copies(name, tile["id"], things)
                    problem = edits.check(original, things, moves, copies)
                    if problem:
                        return {"problem": f"{tile['id']}: {problem}"}
                    try:
                        copies, placed = fixes.take_fires(name, tile["id"], copies)
                    except ValueError as error:
                        return {"problem": str(error)}
                    in_shops = {key: moves.pop(key) for key in list(moves) if key.startswith("prop:")}
                    more = [copies[key] for key in copies if copies[key]["of"].startswith("prop:")]
                    copies = {key: copy for key, copy in copies.items() if not copy["of"].startswith("prop:")}
                    if in_shops or more:
                        files.update(props.build(self, name, things, in_shops, more))
                        count += len(in_shops) + len(more)
                    shifted, added, moves, copies = objects.changes(things, moves, copies)
                    kinds = chests.places(things, self.project.chests(name, tile["id"]))
                    if shifted or added or placed or kinds:
                        files.update(objects.build(self, name, tile["id"], things, shifted, added, placed, kinds))
                        count += len(shifted) + len(added) + len(placed) + len(self.project.chests(name, tile["id"]))
                    edited = self.project.blocks(name, tile["id"])
                    spots = self.project.spots(name, tile["id"])
                    if moves or copies or edited or spots:
                        document["objects"][number] = edits.spotted(edits.set_blocks(
                            edits.apply(original, things, moves, copies), edited, self.names.get), spots)
                        count += len(moves) + len(copies) + len(edited) + len(spots)
                    if name == own and name in self.mine:
                        crowded = myregions.crowded(document["objects"][number])
                        document["objects"][number] = finished = myregions.place(document["objects"][number],
                                                                                 myregions.load(self.maps_dir / name))
                    if copies:
                        found = (own, self.read(source)) if own else self.level_for(name, tile["id"])
                        if not found:
                            return {"problem": f"{tile['id']} isn't part of a mission, so shops can't be added to it"}
                        file = self.level_path(found[0])
                        levels[file] = edits.extend_level(levels.get(file, found[1]), tile["id"], things, copies)
                document["objects"] = [o for o in document["objects"] if o["id"] not in models.MADE]
                packed(path, document)
                changed[name.lower()] = self.inside_pak(path)
            for name, saved in self.project.missions.items():
                if name.partition("#")[0] not in missions.names(self):     # its map was imported, and is gone again
                    continue
                file = missions.path(self, name)
                if self.imported(file) != brought:
                    if self.imported(file):
                        left_out.add(self.imported(file))
                    continue
                if own and file.stem.lower() != own:
                    continue
                levels[file] = missions.apply(levels.get(file) or self.read(file), saved)
                count += 1
            if own in self.mine and (made := myregions.load(self.maps_dir / own)):
                levels[source] = myregions.level(levels.get(source) or self.read(source), made, crowded)
                count += len(made)
            else:
                made = []
            if brought:
                return self.pack_import(brought, files, levels, count, keep_id)
            for file, document in levels.items():
                packed(file, document)
            if not count and own not in self.mine:
                return {"problem": "only imported maps have changes. Open one and press \"Build as its own map\""
                        if left_out else "there are no changes to build yet" + (
                            ". The mod you built before is still in the game. Press \"Uninstall mod\" to take it out"
                            if self.mods and (self.mods / edits.PAK_NAME).is_file() else "")}
            beside = bool(own) and not replace          # packed under a name of its own, beside the real level
            if own:
                files = ownmap.repack(files, self.inside_pak(source), levels.get(source) or self.read(source), changed,
                                      self.inside_pak(self.level_path(door)) if replace else ownmap.level_path(own),
                                      sky=self.sky_of(own) if own in self.mine else None,
                                      music=self.music_of(own) if own in self.mine else None)
            looks, text_from = {}, None
            if own in self.mine:                        # its name, story and loading picture
                home = self.maps_dir / own
                try:
                    pictured = (home / "picture.dxt1").read_bytes() if (home / "picture.dxt1").is_file() else None
                    looks, text_from = maplook.files(self.content, self.mods, load_json(home / "map.json"), pictured,
                                                     stock_only=True,
                                                     level=ownmap.level_name(own) if beside else None,
                                                     number=self.number_of(own) if beside else None)
                except (ValueError, OSError) as error:
                    return {"problem": f"the map's name and picture could not be used. {plain(error)}"}
                if myregions.needs_words(made):         # objectives the game has no words for
                    table = self.content / myregions.TABLE
                    looks[f"Dungeons/Content/{myregions.TABLE}"] = myregions.words(table.read_bytes())
                files.update(looks)
            name = ownmap.pak_name(own) if beside else edits.PAK_NAME
            if beside:                                  # what the Mod Manager reads to list the map's diamond
                shown = load_json(self.maps_dir / own / "map.json") if own in self.mine else {}
                number = self.number_of(own) if own in self.mine else ownmap.MISSIONS[door]
                path = ownmap.MANIFEST + ownmap.level_name(own) + ".json"
                files[path] = looks[path] = ownmap.manifest(
                    own, shown.get("name") or own.replace("_", " ").title(), number,
                    maplook.trial_lines(shown.get("trial")) if own in self.mine else None, shown)
            built = self.builds / name
            edits.write_pak(built, files)
            installed = None
            dll = False
            notes = [f"Imported maps ({', '.join(sorted(left_out))}) are not included. Open one and press "
                     "\"Build as its own map\"."] if left_out and not own else []
            if own in self.mine:
                notes += myregions.notes(made)
                try:
                    notes += reach.notes(finished, made, self.names.get)
                except Exception as error:              # only advice: the map is built either way
                    print(f"Could not check the way to the gates: {error!r}")
                if not any(region["kind"] in ("finish", "exitgate") for region in made):
                    notes.append("This map has no end, so players can only leave through the menu. "
                                 "Add an End point or an Exit gate.")
                if beside and maplook.trial_lines(load_json(self.maps_dir / own / "map.json").get("trial")):
                    notes.append("Rewards and modifiers only work with \"Build mod\".")
            if self.mods:
                try:
                    self.mods.mkdir(exist_ok=True)
                    if beside:                          # the mod for the mission and the old all-in-one pak go; other maps stay
                        if self.take_pak(edits.PAK_NAME):
                            notes.append("The mod made with \"Build mod\" was taken out of the game.")
                        self.take_pak(ownmap.LEGACY_PAK)
                    else:                               # the mod for the mission: no map of its own beside it
                        if gone := sum([self.take_pak(old) for old in self.designer_paks()]):
                            notes.append(f"Your Custom Realms maps were taken out of the game ({gone}). \"Build as its own map\" puts each back.")
                    self.take_pak(name)
                    (self.mods / name).write_bytes(built.read_bytes())
                    installed = str(self.mods / name)
                    folder = ownmap.script_folder(self.mods)
                    if beside:
                        number = self.number_of(own) if own in self.mine else ownmap.MISSIONS[door]
                        ownmap.install_script(folder, number, own, maplook.trial_lines(
                            load_json(self.maps_dir / own / "map.json").get("trial")) if own in self.mine else None)
                        label = (load_json(self.maps_dir / own / "map.json").get("name") if own in self.mine else "")
                        dll = ownmap.install_realms(folder.parent, label or own.replace("_", " ").title(), number, own,
                                              maplook.trial_lines(load_json(self.maps_dir / own / "map.json").get("trial"))
                                              if own in self.mine else None,
                                              words=load_json(self.maps_dir / own / "map.json") if own in self.mine else None)
                    else:
                        trial = (maplook.trial_lines(load_json(self.maps_dir / own / "map.json").get("trial"))
                                 if own in self.mine else None)
                        if trial and folder:        # its reward and modifiers need the script, with the mission's own file
                            ownmap.install_script(folder, ownmap.MISSIONS[door], own, trial, level=door)
                        else:
                            ownmap.remove_script(folder)
                            if trial:
                                notes.append("Rewards and modifiers need UE4SS, so they were left out.")
                        if folder:
                            ownmap.remove_realms(folder.parent)
                except PermissionError:
                    return {"problem": "the game is still using this mod. Close the game and build again"}
        shared = sum(not f.startswith(ownmap.LOVIKA) and f not in looks for f in files) if own else 0
        return {"built": str(built), "installed": installed, "moves": count, "files": sorted(files),
                "mission": door, "shared": shared, "text_from": text_from, "dll": dll, "notes": notes}

    def pack_import(self, label, files, levels, count, keep_id=True):
        """An imported map in the game, under mission numbers of its own (one for each level in it), as a pak of its own.

        files, levels: the user's changes to it, from build(). keep_id: leave each level the "id" it came with. The game
        finds a map's chests and objects by it, and takes no id it doesn't know; without one a level borrows only a sky.
        """
        if not (self.imports_dir / f"{label}.pak").is_file():
            return {"problem": "this map comes from an older version. Import its file again, then build"}
        if not self.mods:
            return {"problem": "the game folder wasn't found"}
        if not ownmap.script_folder(self.mods):
            return {"problem": NEEDS_UE4SS}
        one = importmap.imports(self.imports_dir)[label]
        stems = [Path(f).stem for f in one["files"] if f.lower().startswith(importmap.LEVELS)]
        for stem in stems:                                  # kept, so that a map never changes number
            if stem not in one["numbers"]:
                one["numbers"][stem] = self.free_number()
                importmap.save(self.imports_dir, label, one)
        out = {f"Dungeons/Content/{inside}": data
               for inside, data in importmap.game_files(self.content, label, self.imports_dir).items()}
        by_lower = {inside.lower(): inside for inside in out}
        for inside, data in files.items():                  # with the user's changes over it
            out.pop(by_lower.get(inside.lower()), None)
            out[inside] = data
        tables, words = importmap.texts(self.content, label, self.imports_dir)
        out.update({f"Dungeons/Content/{inside}": data for inside, data in tables.items()})
        maps, notes = [], []
        for stem in stems:
            path = self.level_path(stem)
            document = {**(levels.get(path) or self.read(path))}
            sky = str(document.get("ambience-level-id") or document.get("id") or "").lower()
            sky = sky if sky in ownmap.MISSIONS else mymaps.DEFAULT_SKY
            if keep_id and str(document.get("id") or "").lower() in ownmap.MISSIONS:
                document.setdefault("play-intro", False)    # or the mission it is named for shows its opening film
            else:
                document = ownmap.no_id(document, sky)
            slug, number, title = importmap.level_slug(stem), one["numbers"][stem], (
                importmap.own_name(label, stem, self.imports_dir) or importmap.title_of(stem))
            out[ownmap.level_path(slug)] = json.dumps(document, separators=(",", ":")).encode()
            out[f"{ownmap.MANIFEST}{ownmap.level_name(slug)}.json"] = ownmap.manifest(slug, title, number, None, {"name": title})
            words.update(maplook.own_words({"name": title}, ownmap.level_name(slug), number))
            maps.append({"slug": slug, "number": number, "name": title})
        try:
            stock, _ = maplook.current_text(self.content, None, maplook.LOCRES)
            spaces = {space.lower(): space for space in maplook.spaces(stock)}     # the files spell some another way
            out[f"Dungeons/Content/{maplook.LOCRES}"] = maplook.add_keys(
                stock, {(spaces[table.lower()], key): text for (table, key), text in words.items() if table.lower() in spaces})
        except (ValueError, OSError) as error:
            notes.append(f"Its objectives may show no text. {plain(error)}")
        name = ownmap.pak_name(f"imported_{label}")
        built = self.builds / name
        edits.write_pak(built, out)
        folder, dll = ownmap.script_folder(self.mods), False
        try:
            self.mods.mkdir(exist_ok=True)
            self.take_pak(name)
            (self.mods / name).write_bytes(built.read_bytes())
            ownmap.install_script(folder, maps[0]["number"], maps[0]["slug"])
            for each in maps:
                dll = ownmap.install_realms(folder.parent, each["name"], each["number"], each["slug"],
                                            words={"name": each["name"]}) or dll
        except PermissionError:
            return {"problem": "the game is still using this map. Close the game and build again"}
        return {"built": str(built), "installed": str(self.mods / name), "moves": count, "files": sorted(out),
                "maps": maps, "keptId": keep_id, "dll": dll, "notes": notes}

    def build_in_place(self, group):
        """Build a map of the user's own where Creeper Woods is. Unlike build_own it needs no UE4SS."""
        if group not in self.mine:
            return {"problem": "only your own maps can replace a mission"}
        return self.build(own=group, door=mymaps.LOOKS_LIKE, replace=True)

    def designer_paks(self):
        """Every pak of a map of its own in the game (switched on or off), by the name take_pak wants."""
        found = {ownmap.LEGACY_PAK}
        if self.mods and Path(self.mods).is_dir():
            found |= {p.name.removesuffix("disabled") for p in Path(self.mods).glob(ownmap.PAK_PREFIX + "*.pak*")}
        return sorted(found)

    def take_pak(self, name):
        """Remove one of our paks from the game, switched on or off. True if there was one."""
        found = [p for p in (self.mods / name, self.mods / (name + "disabled")) if p.is_file()]
        for path in found:
            path.unlink()
        return bool(found)

    def build_own(self, group, tile_id, mission=None):
        """Build the map being looked at as a map of its own."""
        name = (mission or "").partition("#")[0].lower()
        if group in self.mine:                  # made from nothing: it is started through one of the game's
            name = group
        elif name not in ownmap.MISSIONS:
            found = self.level_for(group, tile_id)
            name = found[0].lower() if found else ""
        if label := self.imported(self.groups[group]) or self.imported(self.level_path(name)):
            return self.build(brought=label)
        if name not in ownmap.MISSIONS and name not in self.mine:
            return {"problem": "this map isn't part of a mission. Open one that is"}
        if not self.mods:
            return {"problem": "the game folder wasn't found"}
        if not ownmap.script_folder(self.mods):
            return {"problem": NEEDS_UE4SS}
        return self.build(own=name, door=mymaps.LOOKS_LIKE if name in self.mine else name)

    def unbuild(self):
        """Take our mods out of the game. The moves stay in the project."""
        if not self.mods:
            return {"removed": None}
        removed, stuck = [], []
        for name in (edits.PAK_NAME, *self.designer_paks()):    # each part on its own, so one that is in use
            try:                                                # does not stop the others
                if self.take_pak(name):
                    removed.append(name)
            except PermissionError:
                stuck.append(name)
        folder = ownmap.script_folder(self.mods)
        if folder:
            for what, work in (("the Custom Realms map and its reward helper", lambda: ownmap.remove_realms(folder.parent)),
                               ("the script mod", lambda: ownmap.remove_script(folder))):
                try:
                    work()
                except PermissionError:
                    stuck.append(what)
        if stuck:
            return {"problem": "the game is still using " + ", ".join(stuck) + ". Close the game and try again"
                               + (f". Removed so far: {', '.join(removed)}" if removed else "")}
        return {"removed": ", ".join(removed) or None}

    def placements(self, group, tile_id, tile, animations, systems, chests):
        """What the level puts into this tile while it is played, and which mobs it may send: (parts, mobs, problems)."""
        found = self.level_for(group, tile_id)
        if not found or group.lower().startswith("lobby"):
            return [], [], []
        parts, problems, made = [], [], {}
        level = missions.apply(found[1], self.project.missions.get(found[0], {}))
        for asset, pos, size in placed.spots(level, tile_id, tile):
            try:
                if asset not in made:
                    made[asset] = placed.blueprint(self.library, asset, self.library_lock)
                    if not made[asset]:
                        problems.append(f"no model for {asset.rsplit('/', 1)[1]}")
                for part in made[asset]:
                    one = placed.moved(part, pos, size)
                    if not (kind := placed.chest_name(asset)) or "Chest_Reward" not in asset:
                        kind = None
                    elif asset == placed.CHEST and any(r["pos"] == pos and r.get("type") == "loot"
                                                       for r in tile.get("regions", [])):
                        kind = None                                # its spot is already labelled
                    else:
                        kind = f"reward: {kind}"
                    parts.append({**one, "chest": kind, "spot": tuple(pos)})
            except Exception as e:
                problems.append(f"{asset.rsplit('/', 1)[1]}: {type(e).__name__}: {e}")
        return (self.model_list(tile_id, group, animations, systems, parts, chests),
                placed.mobs(level, tile_id), problems)

    def mob_spots(self, group, tile_id, tile, animations, systems):
        """Which mobs each spawn spot may bring out, and one model of each: (spots, {type: parts})."""
        found = self.level_for(group, tile_id)
        if not found or group.lower().startswith("lobby"):
            return [], {}
        level = missions.apply(found[1], self.project.missions.get(found[0], {}))
        spawns = mobmodels.spawns(self, level, tile_id, tile)
        models_of = {}
        for kind in dict.fromkeys(t for spot in spawns for t in spot["types"]):
            if parts := mobmodels.model(self, kind):
                models_of[kind] = self.model_list(tile_id, group, animations, systems, parts)
        return spawns, models_of

    def here(self, group, tile_id, number=None, key=None, choice=None, mission=None):
        """What can be set in a mission map or at one of its marked areas; with a key, set it first."""
        found = self.level_for(group, tile_id)
        mission = (mission or "").partition("#")[0]          # a side area goes by its mission
        if mission in missions.names(self):     # several missions can share a map: the one being looked at
            found = (mission, self.read(missions.path(self, mission)))
        if group.lower().startswith("lobby") or not found or found[0] not in missions.names(self):
            return {"mission": None}
        level_name = found[0]
        original, _ = self.original(group, tile_id)
        if number is not None and not 0 <= number < len(original.get("regions", [])):
            return {"mission": None}                     # a spot added here, with nothing of the level's on it
        if key:
            with self.edit_lock:
                if key.startswith("spot:"):
                    n = int(key[5:])
                    region = original["regions"][n]
                    if not missions.spot_allowed(self, found[1], tile_id, region):
                        raise ValueError("mobs can't be set at this spot")
                    mob = (choice or {}).get("mob")
                    if mob and mob not in missions.mob_types(self):
                        raise ValueError(f"no mob called {mob}")
                    count = (choice or {}).get("count", 1)
                    if not isinstance(count, int) or not 1 <= count <= 12:
                        raise ValueError("between 1 and 12 mobs")
                    self.project.put_spot(group, tile_id, n,
                                          mob and {"mob": mob, "pos": region["pos"], "count": count})
                else:
                    if key.startswith("reward:"):
                        tidy = choice if choice in [asset for asset, _ in missions.CHEST_CHOICES] else None
                    else:
                        tidy = (missions.clean_waves if key.startswith("wave:") else missions.clean)(choice)
                    self.project.put_mission(level_name, key, tidy)
        return missions.here(self, level_name, tile_id, original, self.project.spots(group, tile_id),
                             self.project.missions.get(level_name, {}), number)

    def chest(self, group, tile_id, key, kind=None, keep=False):
        """What kind a chest of the map is and can be; with "keep", set it first (no kind: the game's)."""
        _, things = self.original(group, tile_id)
        if key not in things or not key.startswith("object:"):
            return {"chest": None}
        layer, _, actor = key.split(":")[1].rpartition("/")
        saved = self.project.chests(group, tile_id).get(key)
        with self.library_lock:
            found = chests.view(self, group, tile_id + layer, int(actor), saved and saved["kind"])
        if keep and found["chest"]:
            if kind and kind not in [k for k, _ in chests.KINDS]:
                raise ValueError(f"no chest called {kind}")
            if kind == found["chest"]["game"]:
                kind = None
            with self.edit_lock:
                self.project.put_chest(group, tile_id, key, kind and {"kind": kind, "pos": things[key]["pos"]})
            found["chest"]["chosen"] = kind
        return found

    def parts_of(self, piece, group, changes):
        """The objects of a map with its chests changed, or None to read them as the game has them."""
        if not changes:
            return None
        with self.library_lock:
            file = self.library.map_for(piece, group)
            data = chests.changed(self, chests.joined(file), changes)
            return self.library.scene(piece, group, world=models.Package.from_bytes(data))

    def tile(self, group, tile_id):
        started = time.time()
        original, things = self.original(group, tile_id)
        moved = self.project.moves(group, tile_id, things)
        copies = self.project.copies(group, tile_id, things)
        if edits.check(original, things, moved, copies):
            moved, copies = {}, {}
        edited = self.project.blocks(group, tile_id)
        spots = self.project.spots(group, tile_id)
        tile = edits.spotted(edits.set_blocks(edits.apply(original, things, moved, copies, 1), edited,
                                              self.names.get, 1), spots)
        used = set()

        blocks = self.pack_blocks(tile, used)
        animations = {}                         # shared by every model that moves the same way
        systems = {}                            # and every particle system that is used
        areas, problems, foreign = [], [], {}
        pack = self.group_pack.get(group.lower(), FALLBACK_PACK)
        sky = self.sky(group, tile_id)
        kinds = chests.places(things, self.project.chests(group, tile_id))
        def layered(lights):                    # the objects that only stand there under these lights
            layer = lights and lights.get("layer")
            if not layer:
                return []
            parts = self.model_list(tile_id + layer, group, animations, systems,
                                    self.parts_of(tile_id + layer, group, kinds.get(layer)))
            return [{**part, "actor": f"{layer}/{part['actor']}"} for part in parts]
        try:
            for area in self.prefabs(group, tile_id, tile):
                variants = [self.variant(group, piece, keys, sky, used, animations, systems)
                            for piece, keys in area["variants"]]
                areas.append({**area, "variants": variants})
        except Exception as e:                   # the tile itself is still worth showing
            problems.append(f"prefabs: {type(e).__name__}: {e}")
        for key in {copy["of"] for copy in copies.values() if copy["of"].startswith("piece:")}:
            try:
                foreign[key] = self.piece_area(sky, self.piece_at(key), used, animations, systems)
            except Exception as e:
                problems.append(f"{key}: {type(e).__name__}: {e}")
        travels = {}
        try:
            travels = travel.destinations(self, self.levels_using(group), tile_id)
        except Exception as e:                   # the tile itself is still worth showing
            problems.append(f"travel doors: {type(e).__name__}: {e}")
        labels = []
        extra, mob_names, missing = self.placements(group, tile_id, tile, animations, systems, labels)
        problems += missing
        spawns, mob_models = self.mob_spots(group, tile_id, tile, animations, systems)
        palette = [self.describe(pack, block, value) for block, value in sorted(used)]
        return {
            "mobSpots": spawns, "mobModels": mob_models, "travels": travels,
            "id": tile_id, "group": group, "lighting": sky, "size": tile["size"], "pack": self.pack_table(pack)[0].name,
            "doors": tile.get("doors", []), "regions": tile.get("regions", []), "palette": palette,
            "movable": edits.with_copies(things, copies), "moved": moved, "copies": copies,
            "edited": edited, "spots": spots, "prefabs": areas, "pieces": foreign, "problems": problems,
            "models": self.model_list(tile_id, group, animations, systems, self.parts_of(tile_id, group, kinds.get("")),
                                      labels) + extra, "mobs": mob_names,
            "chests": labels, "chestKinds": self.project.chests(group, tile_id),
            "dayModels": layered(sky), "nightModels": layered(sky and sky["night"]),
            "animations": animations, "particles": systems, **blocks,
            "seconds": round(time.time() - started, 2),
        }


NEEDS_UE4SS = "this needs UE4SS in the game. The Dungeons Mod Manager can install it"


def plain(error):
    """What went wrong, in words for whoever is using the Designer. The console keeps the technical line."""
    if isinstance(error, FileNotFoundError) and error.filename:
        return (f"A file is missing: {error.filename}. If it is one of the game's, unpack them again in "
                "Settings > Game files and folders.")
    if isinstance(error, PermissionError) and error.filename:
        return f"Windows is blocking {error.filename}. Close the game and anything else using it."
    if isinstance(error, OSError) and error.errno == 28:
        return "The disk is full."
    return f"Something went wrong ({type(error).__name__}: {error}). The Designer's window has the details."


class Handler(BaseHTTPRequestHandler):
    game = None
    importing = threading.Lock()
    protocol_version = "HTTP/1.1"               # the page asks for hundreds of pictures: over a few open connections
    disable_nagle_algorithm = True              # an answer goes out at once, not when the next one fills it up

    def send(self, body, kind="application/json", status=200):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    busy, counting = 0, threading.Lock()        # how many requests that may change a file are running: app.py waits for them

    def do_POST(self):
        with Handler.counting:
            Handler.busy += 1
        try:
            self.answer()
        finally:
            with Handler.counting:
                Handler.busy -= 1

    def answer(self):
        # Only this viewer's own page may change things. A page elsewhere can't send this kind of request
        # here without asking first, and nothing here says yes.
        host = self.headers.get("Host", "")
        origin = self.headers.get("Origin")
        if (host.split(":")[0] not in ("127.0.0.1", "localhost") or (origin and origin != f"http://{host}")
                or self.headers.get("Content-Type", "").split(";")[0] != (
                    "application/octet-stream" if self.path.startswith(("/api/import?", "/api/minecraftfile?"))
                    else "application/json")):
            self.close_connection = True                     # what it sent has not been read
            return self.send({"error": "not allowed"}, status=403)
        try:
            length = int(self.headers.get("Content-Length", 0))
            if self.path.startswith("/api/import?"):
                return self.send(self.take_import(length))
            if self.path.startswith("/api/minecraftfile?"):
                return self.send(self.take_building(length))
            if length > MOST_CHANGES:
                self.close_connection = True
                while length > 0 and (chunk := self.rfile.read(min(length, 1 << 20))):      # all of it, or the page never sees the answer
                    length -= len(chunk)
                return self.send({"error": "This map has too many changed blocks to save. Undo some of them."}, status=413)
            body = json.loads(self.rfile.read(length) or b"{}")
            if self.path in ("/api/setblocks", "/api/edit") or (self.path == "/api/regions" and body.get("regions") is not None):
                mine, last = self.headers.get("X-Page"), self.game.opened.get(f"{body.get('group')}/{body.get('id') or body.get('group')}")
                if mine and last and mine != last:
                    return self.send({"error": "This map was opened in another window since. Open it here again to go on."}, status=409)
            if self.path == "/api/setup":
                return self.send(self.first_run.start(*(str(body.get(k, "")) for k in ("game", "key", "into", "have"))))
            if self.path == "/api/edit":
                return self.send(self.game.edit(body["group"], body["id"], body["moves"], body.get("copies"),
                                                body.get("add"), body.get("near"),
                                                body.get("turn"), face=body.get("face"),
                                                edited=body.get("edited")))
            if self.path == "/api/preview":          # what is under something while it is being carried
                return self.send(self.game.edit(body["group"], body["id"], body["moves"], body.get("copies"), keep=False,
                                                edited=body.get("edited")))
            if self.path.startswith("/api/myprefabs/"):  # the user's saved boxes of blocks
                folder, what = myprefabs.folder(self.game.project.path.parent.parent), self.path.rsplit("/", 1)[1]
                if what == "list":
                    return self.send({"prefabs": myprefabs.listing(folder)})
                if what == "load":
                    return self.send(myprefabs.load(folder, body["name"]))
                if what == "save":
                    return self.send(myprefabs.save(folder, body["name"], body["size"], body["ids"], body["data"],
                                                    body.get("replace", False)))
                if what == "remove":
                    return self.send(myprefabs.remove(folder, body["name"]))
            if self.path == "/api/world/open":
                return self.send(self.game.worlds.open(body["folder"], body["across"], body["middle"]))
            if self.path == "/api/world/blocks":       # changed blocks of a whole world
                return self.send(self.game.worlds.open_[body["key"]].change(body["blocks"]))
            if self.path == "/api/world/marks":        # its entrances and exits
                return self.send(self.game.worlds.open_[body["key"]].mark(body["marks"]))
            if self.path == "/api/turnblocks":       # block data after a quarter turn, for a turned paste
                return self.send({"data": [edits.turn_value(self.game.names.get(number) or "", value)
                                           for number, value in body["pairs"]]})
            if self.path == "/api/backup":            # the project as it is, kept before something large
                return self.send({"backup": self.game.project.backup()})
            if self.path == "/api/here":             # what can be set in a map, or at one spot
                return self.send(self.game.here(body["group"], body["id"], body.get("region"), body.get("key"),
                                                body.get("choice"), body.get("mission")))
            if self.path == "/api/chest":            # which kind a chest of the map is
                return self.send(self.game.chest(body["group"], body["id"], body["key"], body.get("kind"), "kind" in body))
            if self.path == "/api/setblocks":
                return self.send(self.game.put_blocks(body["group"], body["id"], body["blocks"]))
            if self.path == "/api/build":
                return self.send(self.game.build_in_place(body["own"]) if body.get("own") else self.game.build())
            if self.path == "/api/regions":          # the regions made for a map of the user's own
                return self.send(self.game.regions(body["group"], body.get("regions")))
            if self.path == "/api/check":            # rooms, narrow spots, dead ends and so on
                return self.send(self.game.check(body["group"], body["id"], body["what"], body.get("jump", 0)))
            if self.path == "/api/lookmodels":       # what gates, levers and the like look like
                return self.send(self.game.look_models(body["assets"]))
            if self.path == "/api/look":             # a map of the user's own: its words and loading picture
                return self.send(self.game.look(body["group"], body.get("look"), body.get("picture"), body.get("trial")))
            if self.path == "/api/newmap":
                return self.send(self.game.new_map(body.get("name", ""), body.get("size") or mymaps.SIZE))
            if self.path == "/api/minecraft":
                return self.send(self.take_world(body))
            if self.path == "/api/playimport":
                if str(body["label"]) not in importmap.imports(self.game.imports_dir):
                    return self.send({"problem": "that map isn't imported any more"})
                return self.send(self.game.build(brought=str(body["label"]), keep_id=bool(body.get("keepId", True))))
            if self.path == "/api/unimport":
                return self.send(self.drop_import(str(body["label"])))
            if self.path == "/api/buildown":
                return self.send(self.game.build_own(body["group"], body["id"], body.get("mission")))
            if self.path == "/api/unbuild":
                return self.send(self.game.unbuild())
            return self.send({"error": "not found"}, status=404)
        except Exception as e:
            print(f"error for {self.path}: {type(e).__name__}: {e}")
            return self.send({"error": plain(e)}, status=500)

    def take_world(self, body):
        """Part of a Minecraft world as a new map."""
        world = mcread.world_info(Path(str(body.get("world", ""))))
        if not world or world["problem"]:
            return {"problem": world["problem"] if world else "that isn't a Minecraft world. Choose the folder with level.dat in it"}
        try:
            whole = [int(v) for v in (*body["from"], *body["to"])]
            low, high = (None if body.get(k) in (None, "") else int(body[k]) for k in ("low", "high"))
        except (KeyError, TypeError, ValueError):
            return {"problem": "the corners must be whole numbers"}
        first = min(whole[0], whole[2]), min(whole[1], whole[3])
        last = max(whole[0], whole[2]), max(whole[1], whole[3])
        if max(b - a for a, b in zip(first, last)) >= mymaps.MAX_SIDE:
            return {"problem": f"a map can be at most {mymaps.MAX_SIDE} blocks long and wide"}
        place = body.get("place") if body.get("place") in world["places"] else world["places"][0]
        at, kit = world["player"], bool(body.get("kit"))
        near = at[:3] if at and at[3] == place and first[0] <= at[0] <= last[0] and first[1] <= at[2] <= last[1] else None
        try:
            boxes, missing, marks = mcread.read_world(Path(world["folder"]), first, last, place)
            built = {}
            if place == "overworld" and not kit:           # what was built in it with "Whole Minecraft world"
                built = {at: block for at, block in self.game.worlds.changes(world["folder"]).items()
                         if first[0] <= at[0] <= last[0] and first[1] <= at[2] <= last[1]}
                boxes = bigworld.put_in(boxes, built)
            made = self.game.from_minecraft(body.get("name", ""), boxes, kit, body.get("pack"), world["name"], first=first,
                                            last=last, low=low, high=high, near=near, marks=marks if kit else ())
        except ValueError as error:
            return {"problem": str(error)}
        if missing:
            made["notes"].append(f"{missing} chunks were never generated in Minecraft, so they are empty.")
        if built:
            made["notes"].append(f"{len(built)} blocks you changed in the whole world are in it too.")
        return made

    def take_building(self, length):
        """A schematic or structure file, sent by the page as it is, as a new map."""
        asked = {key: values[0] for key, values in parse_qs(urlparse(self.path).query).items()}
        file = asked.get("file", "")
        self.close_connection = True                        # until all of it has been read
        if length > MOST_BUILDING:
            return {"problem": f"{file} is too big"}
        data = bytearray()
        while len(data) < length and (chunk := self.rfile.read(min(length - len(data), 1 << 20))):
            data += chunk
        if len(data) < length:
            return {"problem": f"{file} did not arrive in full. Try again"}
        self.close_connection = False
        try:
            return self.game.from_minecraft(asked.get("name", ""), mcread.read_file(file, bytes(data)),
                                            asked.get("kit") == "1", asked.get("pack"), file)
        except ValueError as error:
            return {"problem": str(error)}

    def take_import(self, length):
        """An old map's .pak or .zip, sent by the page as it is: read into the game files, and the lists made again."""
        name = parse_qs(urlparse(self.path).query).get("name", ["map.pak"])[0]
        self.close_connection = True                        # until all of it has been read
        if length > importmap.MOST:
            return {"problem": f"{name} is too big"}
        with tempfile.TemporaryDirectory() as temp:
            file, left = Path(temp) / "sent", length
            with open(file, "wb") as out:
                while left and (chunk := self.rfile.read(min(left, 1 << 20))):
                    out.write(chunk)
                    left -= len(chunk)
            if left:
                return {"problem": f"{name} did not arrive in full. Try again"}
            self.close_connection = False
            with self.importing:
                game = self.game
                try:
                    done, problems = importmap.bring(file, name, game.content, game.imports_dir)
                except (ValueError, KeyError, IndexError, zipfile.BadZipFile, struct.error, zlib.error) as error:
                    print(f"import of {name}: {type(error).__name__}: {error}")
                    return {"problem": str(error) if type(error) is ValueError else f"{name} is damaged, or not a map"}
                if done:
                    self.first_run.ready(game.content, game.mods)
        made = [{"label": one["label"], "from": one["from"], "again": one["again"], "kept": len(one["kept"]),
                 "levels": [Path(f).stem for f in one["made"] if f.lower().startswith(importmap.LEVELS)]} for one in done]
        return {"made": made, "problems": problems, **({} if made else {"problem": "; ".join(problems)})}

    def drop_import(self, label):
        with self.importing:
            game = self.game
            if label not in importmap.imports(game.imports_dir):
                return {"problem": "that map isn't imported any more"}
            numbers = importmap.imports(game.imports_dir)[label]["numbers"]
            if game.mods and numbers:                       # out of the game too, if it was put there
                try:
                    game.take_pak(ownmap.pak_name(f"imported_{label}"))
                    if folder := ownmap.script_folder(game.mods):
                        for stem in numbers:
                            ownmap.remove_realms(folder.parent, importmap.level_slug(stem))
                except PermissionError:
                    return {"problem": "the game is still using it. Close the game first"}
            gone = importmap.remove(game.content, label, game.imports_dir)
            self.first_run.ready(game.content, game.mods)
        return {"removed": len(gone)}

    def do_GET(self):
        # Only answer to this PC's own name, so another web page can't read through us.
        if self.headers.get("Host", "").split(":")[0] not in ("127.0.0.1", "localhost"):
            return self.send({"error": "wrong host"}, status=403)
        url = urlparse(self.path)
        query = {k: v[0] for k, v in parse_qs(url.query).items()}
        try:
            if url.path == "/setup" or (url.path in ("/", "/index.html") and not self.game):
                return self.send((HERE / "web" / "setup.html").read_bytes(), "text/html; charset=utf-8")
            if url.path == "/api/setup/status":
                return self.send(self.first_run.status())
            if url.path == "/guide":
                return self.send(guide.page(HERE / "web" / "guide.md").encode(), "text/html; charset=utf-8")
            if url.path in ("/", "/index.html"):
                return self.send((HERE / "web" / "index.html").read_bytes(), "text/html; charset=utf-8")
            if url.path in ("/viewer.js", "/blocks.js", "/select.js", "/missions.js", "/wholemap.js", "/world.js", "/marks.js", "/ingame.js", "/regions.js", "/grade.js", "/post.js", "/dxt1.js", "/look.js", "/finders.js", "/scatter.js"):
                return self.send((HERE / "web" / url.path[1:]).read_bytes(), "text/javascript; charset=utf-8")
            if url.path == "/api/missions":
                return self.send({"missions": [each for name in missions.names(self.game)
                                               for each in (name, *layout.areas(self.game, name))]})
            if url.path == "/api/minecraft":                # the worlds on this PC, or the one in a given folder
                if query.get("folder"):
                    world = mcread.world_info(Path(query["folder"].strip().strip('"')))
                    return self.send({"worlds": [world] if world else []})
                return self.send({"worlds": mcread.worlds(), "packs": self.game.minecraft_packs(), "kitPack": mymaps.PACK})
            if url.path == "/api/world/progress":
                return self.send(self.game.worlds.progress(query["key"]))
            if url.path == "/api/world/start":
                return self.send(self.game.worlds.start(query["key"]))
            if url.path == "/api/world/area":
                return self.send(self.game.worlds.open_[query["key"]].area(int(query["x"]), int(query["z"])), "application/octet-stream")
            if url.path == "/api/world/top":
                return self.send(self.game.worlds.open_[query["key"]].top(), "application/octet-stream")
            if url.path == "/api/imports":
                return self.send(self.game.import_list())
            if url.path == "/api/layout":
                return self.send(layout.chain(self.game, query["name"]))
            if url.path == "/api/tiles":
                return self.send(self.game.tile_list())
            if url.path == "/api/tile":
                if self.headers.get("X-Page"):
                    self.game.opened[f"{query['group']}/{query['id']}"] = self.headers["X-Page"]
                return self.send(self.game.tile(query["group"], query["id"]))
            if url.path == "/api/blocks":
                return self.send({"blocks": self.game.block_catalogue(query["group"], query["id"])})
            if url.path == "/api/pieces":
                return self.send({"pieces": self.game.catalogue(query["group"], query["id"])})
            if url.path == "/api/piece":
                return self.send(self.game.piece(query["group"], query["id"], query["piece"]))
            if url.path.startswith("/hud/"):
                image = hud.picture(self.game.content, url.path[5:])
                if image:
                    return self.send(image, "image/png")
            if url.path.startswith("/modeltex/"):
                image = self.game.library.textures.get(unquote(url.path[10:]))
                if image:
                    return self.send(image, "image/png")
            if url.path.startswith("/tex/"):
                path = (self.game.packs / unquote(url.path[5:])).resolve()
                if path.suffix == ".png" and path.is_relative_to(self.game.packs.resolve()) and path.is_file():
                    return self.send(path.read_bytes(), "image/png")
            return self.send({"error": "not found"}, status=404)
        except Exception as e:
            print(f"error for {self.path}: {type(e).__name__}: {e}")
            return self.send({"error": plain(e)}, status=500)

    def log_message(self, fmt, *args):
        if "/tex/" not in self.path and "/modeltex/" not in self.path:
            print(fmt % args)


class Server(ThreadingHTTPServer):
    # Windows otherwise lets a second viewer share the port, and the older one keeps answering.
    allow_reuse_address = sys.platform != "win32"


OTHER_PORTS = (18765, 28765, 38765)     # tried in this order when the usual one is taken. Fixed, so a page keeps its settings


def is_designer(port):
    """Whether what answers on that port is a Designer."""
    try:
        with urlopen(f"http://127.0.0.1:{port}/api/setup/status", timeout=2) as reply:
            return "hasKey" in json.loads(reply.read(1 << 16))
    except (OSError, ValueError, HTTPException):
        return False


def make_server(argv=None):
    """The viewer's server, ready to serve, its address and whether a browser was asked for."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--content", type=Path, help="your extracted Dungeons/Content folder")
    parser.add_argument("--setup", action="store_true", help="show the first-run screen, whatever is already there")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--open", action="store_true", help="open the viewer in your browser")
    parser.add_argument("--project", type=Path, help="where your moves are saved (default: DevKit/Projects/mod.json)")
    parser.add_argument("--mods", type=Path, help="the game's ~mods folder (found by itself for Steam)")
    args = parser.parse_args(argv)
    saved = firstrun.load()
    content = args.content or next((Path(c) for c in (saved.get("content"), DEFAULT_CONTENT)
                                    if firstrun.has_files(c)), None)
    if args.content and not firstrun.has_files(content):
        sys.exit(f"No game files found in {content}")
    mods = args.mods
    if not mods and saved.get("game"):
        try:
            mods = firstrun.unpack.find_paks(saved["game"])[0].parent / "~mods"
        except (ValueError, OSError):                       # the game was moved, or its drive is not there
            mods = None
    mods = mods or edits.find_mods_folder()

    def ready(content, found_mods):
        Handler.game = Game(content, args.project, args.mods or found_mods)

    Handler.first_run = firstrun.Setup(ready)
    if content and not args.setup:
        ready(content, mods)
    server = None
    for port in (args.port, *OTHER_PORTS):
        try:
            server = Server(("127.0.0.1", port), Handler)
            break
        except OSError:                                     # taken: by another Designer, or by another program
            if is_designer(port):
                sys.exit(f"Dungeons Designer is already open (port {port} is in use).\nClose the other window first.")
    if not server:
        sys.exit("Dungeons Designer could not start: other programs use all of its ports "
                 f"({', '.join(map(str, (args.port, *OTHER_PORTS)))}).")
    address = f"http://127.0.0.1:{port}/"
    found = f"{len(Handler.game.groups)} object groups found" if Handler.game else "First run: set up in the browser"
    print(f"Dungeons Designer: {address}  (close this window to stop)\n{found}.")
    return server, address, args.open


def main():
    server, address, wants_browser = make_server()
    if wants_browser:
        webbrowser.open(address)
    server.serve_forever()


if __name__ == "__main__":
    main()
