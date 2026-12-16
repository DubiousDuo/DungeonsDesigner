"""Reads the game's particle systems into the handful of numbers the cell viewer needs to imitate them.

The viewer does not run Unreal's particle engine: it keeps each emitter's spawn rate, lifetime, size, movement
and colour, and draws simple squares, soft glows or the emitter's sprite sheet.
"""
import re

import models

# material name -> (shape the viewer draws, sprite sheet columns and rows, adds light, opacity)
LOOKS = (("radial", "soft", (1, 1), True, 0.45), ("pixelparticle", "square", (1, 1), False, 1.0),
         ("fireside", "flame", (4, 2), False, 1.0), ("firedroplet", "flame", (4, 2), False, 1.0),
         ("smokeball", "smoke", (8, 4), False, 0.55), ("godray", "beam", (1, 1), True, 0.3),
         ("mist", "soft", (1, 1), False, 0.6), ("skullsoul", "skull", (1, 1), False, 0.85))
SPRITES = {"flame": ("fireside", "firedroplet"), "smoke": ("smokeballvariation",), "skull": ("skullsoul",)}
LOW_DETAIL = re.compile(r"[(]?(LQ|MQ)[)]?$")       # the same emitter again for slower machines
SAMPLES = 8                                          # points kept along a particle's life
FIRE = [1.0, 0.45, 0.05]                             # for flames the game leaves to their material


def _entries(dist):
    """(minimum, maximum) pairs along a cooked lookup table, or [] if there is none."""
    table = (dist or {}).get("Table") or {}
    values = table.get("Values") or []
    if not values:
        return []
    op, stride, count = table.get("Op", 0), table.get("EntryStride") or 0, table.get("EntryCount") or 1
    stride = stride or len(values) // count
    out = []
    for i in range(count):
        entry = values[i * stride:(i + 1) * stride]
        if not entry:
            break
        if op == 2:
            half = table.get("SubEntryStride") or len(entry) // 2
            out.append((entry[:half], entry[half:half * 2]))
        elif op == 0 and len(entry) == 2:            # a plain range stored without an operation
            out.append((entry[:1], entry[1:]))
        else:
            out.append((entry, entry))
    return out


def spread(dist, size=1, default=0.0):
    """A starting value: [lowest, highest], each a list of `size` numbers."""
    entries = _entries(dist)
    if not entries:
        return [[default] * size, [default] * size]
    return [(list(side) + [side[-1]] * size)[:size] for side in entries[0]]


def over_life(dist, size=1, default=1.0):
    """SAMPLES values along a particle's life (the middle of the range where it is random)."""
    entries = _entries(dist)
    if not entries:
        return [[default] * size for _ in range(SAMPLES)]
    table = dist["Table"]
    scale, bias = table.get("TimeScale") or 0.0, table.get("TimeBias") or 0.0
    out = []
    for n in range(SAMPLES):
        at = max(0.0, min(len(entries) - 1.0, (n / (SAMPLES - 1) - bias) * scale))
        i = int(at)
        low, high = entries[i], entries[min(i + 1, len(entries) - 1)]
        first = [(a + b) / 2 for a, b in zip(*low)]
        second = [(a + b) / 2 for a, b in zip(*high)]
        mixed = [a + (b - a) * (at - i) for a, b in zip(first, second)]
        out.append((mixed + [mixed[-1]] * size)[:size])
    return out


def _set_by_map(pkg, props, given):
    """A module's settings with those the placed component overrides (a torch's colour, a chimney's smoke)."""
    out = dict(props)
    for key, dist in props.items():
        index = dist.get("Distribution") if isinstance(dist, dict) else None
        if not index or index <= 0:
            continue
        source = pkg.exports[index - 1]
        if not pkg.ref_name(source["class"]).endswith("ParticleParameter"):
            continue
        how = pkg.props(source)
        value = given.get(how.get("ParameterName"))
        if value is None:
            continue
        if value[0] == "color":
            table = {"Op": 1, "EntryStride": 3, "Values": list(value[1])}
        else:
            low, high = sorted(value[1])
            # the game rescales the number it is given; settings left at their defaults (0 to 1) are not saved
            first, last, start, end = (v[0] if isinstance(v, tuple) else v for v in
                                       (how.get("MinInput", 0.0), how.get("MaxInput", 1.0),
                                        how.get("MinOutput", 0.0), how.get("MaxOutput", 1.0)))
            span = (last - first) or 1.0
            low, high = (start + (min(max(v, first), last) - first) / span * (end - start) for v in (low, high))
            table = {"Op": 2, "EntryStride": 2, "SubEntryStride": 1, "Values": [low, high]}
        out[key] = {"Table": table}
    return out


def parameters(listed):
    """A component's InstanceParameters as {name: ("color", rgb) or ("number", (lowest, highest))}."""
    out = {}
    for item in listed or []:
        kind, name = item.get("ParamType") or "", item.get("Name")
        if kind.endswith("PSPT_Color"):
            out[name] = ("color", tuple(v / 255 for v in item.get("Color", (255, 255, 255, 255))[:3]))
        elif kind.endswith("PSPT_Scalar"):
            out[name] = ("number", (item.get("Scalar", 0.0),) * 2)
        elif kind.endswith("PSPT_ScalarRand"):
            out[name] = ("number", (item.get("Scalar_Low", 0.0), item.get("Scalar", 0.0)))
    return out


def _sprite(lib, material, shape):
    """Key into lib.textures for an emitter's sprite sheet."""
    seen = 0
    while material and seen < 4:
        pkg, parent = lib.package(material), None
        for i, item in enumerate(pkg.imports if pkg else []):
            index = -(i + 1)
            if item["class"] == "Texture2D" and any(word in material.lower() or word in item["name"].lower()
                                                    for word in SPRITES[shape]):
                if not any(word in item["name"].lower() for word in ("cloud", "gradient")):
                    path = pkg.package_of(index)
                    if path not in lib.textures:
                        texture = lib.package(path)
                        image = texture and models.texture_png(texture)
                        if image:
                            lib.textures[path] = image
                    if path in lib.textures:
                        return path
            elif item["class"].startswith("Material") and item["name"] != pkg.path.stem \
                    and not item["name"].startswith("Default__"):
                parent = pkg.package_of(index)
        material, seen = parent, seen + 1
    return None


def emitters(lib, path, given=None):
    """Every emitter of a particle system that the viewer can draw, as one placed copy of it is set up."""
    given = given or {}
    pkg = lib.package(path)
    if not pkg:
        return []
    system = next((e for e in pkg.exports if pkg.ref_name(e["class"]) == "ParticleSystem"), None)
    if not system:
        return []

    def export(index):
        return pkg.exports[index - 1] if index and index > 0 else None

    out = []
    for index in pkg.props(system).get("Emitters", []):
        emitter = export(index)
        if not emitter:
            continue
        own = pkg.props(emitter)
        if LOW_DETAIL.search(own.get("EmitterName") or "") or not own.get("LODLevels"):
            continue
        level = pkg.props(export(own["LODLevels"][0]))
        if level.get("bEnabled") is False or level.get("TypeDataModule"):
            continue                                  # switched off, or made of meshes, ribbons or GPU sprites
        required = pkg.props(export(level["RequiredModule"]))
        material = required.get("Material") or 0
        material = pkg.package_of(material) if material < 0 else None
        name = (material or "").rsplit("/", 1)[-1].lower()
        look = next((entry for entry in LOOKS if entry[0] in name), None)
        if not look:
            continue
        _, shape, sheet, adds, opacity = look
        modules = {}
        for i in level.get("Modules", []):
            module = export(i)
            if module:
                props = pkg.props(module)
                if props.get("bEnabled") is not False:
                    modules[pkg.ref_name(module["class"]).replace("ParticleModule", "")] = _set_by_map(pkg, props, given)

        def get(kind, key):
            return (modules.get(kind) or {}).get(key)

        spawn = _set_by_map(pkg, pkg.props(export(level["SpawnModule"])), given) if level.get("SpawnModule") else {}
        rate = over_life(spawn.get("Rate"), 1, 0.0)
        scale = over_life(spawn.get("RateScale"), 1, 1.0)
        rate = sum(a[0] * b[0] for a, b in zip(rate, scale)) / SAMPLES
        burst = 0.0
        for b in spawn.get("BurstList", []):
            most, least = b.get("Count", 0), b.get("CountLow", -1)      # -1: always the full count
            burst += most if least < 0 else (most + least) / 2
        if rate <= 0 and burst <= 0:
            continue
        life = spread(get("Lifetime", "Lifetime"), 1, 1.0)
        size = spread(get("Size", "StartSize"), 3, 25.0)
        screen = required.get("ScreenAlignment") or ""
        align = "upright" if shape == "beam" else "velocity" if screen.endswith("PSA_Velocity") else "face"
        if not screen.endswith(("PSA_Rectangle", "PSA_Velocity")):
            size = [[side[0], side[0], side[0]] for side in size]

        colour = [[1.0, 1.0, 1.0]] * SAMPLES
        alpha = [[1.0]] * SAMPLES
        if "Color" in modules:
            low, high = spread(get("Color", "StartColor"), 3, 1.0)
            colour = [[(a + b) / 2 for a, b in zip(low, high)]] * SAMPLES
            alpha = over_life(get("Color", "StartAlpha"), 1, 1.0)
        if "ColorOverLife" in modules:
            colour = over_life(get("ColorOverLife", "ColorOverLife"), 3, 1.0)
            alpha = over_life(get("ColorOverLife", "AlphaOverLife"), 1, 1.0)
        if "ColorScaleOverLife" in modules:
            times = over_life(get("ColorScaleOverLife", "ColorScaleOverLife"), 3, 1.0)
            fade = over_life(get("ColorScaleOverLife", "AlphaScaleOverLife"), 1, 1.0)
            colour = [[a * b for a, b in zip(c, t)] for c, t in zip(colour, times)]
            alpha = [[a[0] * b[0]] for a, b in zip(alpha, fade)]
        grow = [[1.0, 1.0, 1.0]] * SAMPLES
        for kind in ("SizeMultiplyLife", "SizeScale"):
            if kind in modules:
                times = over_life(get(kind, "LifeMultiplier" if kind == "SizeMultiplyLife" else "SizeScale"), 3, 1.0)
                grow = [[a * b for a, b in zip(g, t)] for g, t in zip(grow, times)]

        if shape == "flame" and all(min(c) > 0.99 and max(c) < 1.01 for c in colour):
            colour = [FIRE] * SAMPLES

        # the game's material gives these their own light; its strength is not kept, so the viewer picks one
        made = {"shape": shape, "adds": adds, "glows": "emissive" in name,
                "opacity": opacity, "sheet": sheet, "align": align,
                "texture": _sprite(lib, material, shape) if shape in SPRITES else None,
                "rate": rate, "burst": round(burst), "period": required.get("EmitterDuration") or 1.0,
                "life": [life[0][0], life[1][0]], "size": [side[:2] for side in size],
                "color": colour, "alpha": [a[0] for a in alpha], "grow": [g[0] for g in grow],
                "velocity": spread(get("Velocity", "StartVelocity"), 3),
                "box": spread(get("Location", "StartLocation"), 3),
                "accel": spread(get("Acceleration", "Acceleration"), 3),
                "drag": spread(get("AccelerationDrag", "DragCoefficientRaw"))[0][0],
                "pull": "AttractorPoint" in modules, "cylinder": None, "cone": None, "orbit": None}
        if "LocationPrimitiveCylinder" in modules:
            made["cylinder"] = [spread(get("LocationPrimitiveCylinder", "StartRadius"), 1, 200.0)[0][0],
                                spread(get("LocationPrimitiveCylinder", "StartHeight"), 1, 200.0)[0][0]]
            made["box"] = spread(get("LocationPrimitiveCylinder", "StartLocation"), 3)
        if "VelocityCone" in modules:
            angle, speed = spread(get("VelocityCone", "Angle")), spread(get("VelocityCone", "Velocity"))
            made["cone"] = {"angle": [angle[0][0], angle[1][0]], "speed": [speed[0][0], speed[1][0]],
                            "toward": list(modules["VelocityCone"].get("Direction", (0.0, 0.0, 1.0)))}
        if "Orbit" in modules:
            made["orbit"] = {"offset": spread(get("Orbit", "OffsetAmount"), 3),
                             "turn": spread(get("Orbit", "RotationAmount"), 3),
                             "spin": spread(get("Orbit", "RotationRateAmount"), 3)}
        out.append(made)
    return out
