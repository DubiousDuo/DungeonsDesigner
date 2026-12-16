"""Reads the lights the game places in its levels, for the viewer's "Game lighting" switch.

Each level has small blueprints for its sun, sky light and fog in Decor/Generated/<level>/light. Several sets
usually exist; the game switches them as you walk into other places. The viewer takes the set that is switched
on to begin with. Torches and lanterns are ordinary light components in the maps (see models.Library.scene).

Night comes in two kinds. The camp has its own: the lights and decorations of the Luminous Night season.
Elsewhere the game keeps a level's lights and regrades the picture through a camera modifier.
"""
import models

models.NESTED_STRUCTS.add("PostProcessSettings")

# levels with a night of their own: the ending of their light files, and of the maps holding the night's objects
OWN_NIGHT = {"lobby": ("_s2", "_S2_theme")}
DAY_LAYER = {"lobby": "_S3_theme"}       # the maps of the season the camp's starting lights belong to
OCEAN_LEVELS = {"abyssalmonument", "coralrise", "radiantravine"}       # these get the other night grade


def linear(colour):
    """A stored colour (0-255, as seen on screen) as amounts of light."""
    return [(v / 255) ** 2.2 for v in colour[:3]]


def _on(props):
    return props.get("bVisible") is not False and props.get("bEnabled") is not False


def _defaults(lib, pkg, depth=0):
    """A blueprint's settings, with those it inherits from its parent blueprint."""
    values = {}
    for i, item in enumerate(pkg.imports):
        if item["class"] == "BlueprintGeneratedClass" and depth < 4:
            parent = lib.package(pkg.package_of(-(i + 1)))
            if parent and parent.path != pkg.path:
                values.update(_defaults(lib, parent, depth + 1))
    own = next((e for e in pkg.exports if e["name"].startswith("Default__")), None)
    if own:
        for name, value in pkg.props(own).items():
            if isinstance(value, dict):              # a blueprint only stores what it changes in a struct
                values[name] = {**values.get(name, {}), **value}
            elif value is not None:
                values[name] = value
    return values


def _post(stored):
    """The post-processing a volume has switched on; Unreal ignores a value whose box is not ticked."""
    on = {name: value for name, value in stored.items() if stored.get(f"bOverride_{name}")}
    wheels = {}
    for region, suffix in (("all", ""), ("shadows", "Shadows"), ("midtones", "Midtones"), ("highlights", "Highlights")):
        for wheel in ("Saturation", "Contrast", "Gamma", "Gain", "Offset"):
            value = on.get(f"Color{wheel}{suffix}")
            if value:
                wheels.setdefault(region, {})[wheel.lower()] = list(value)
    out = {"wheels": wheels}
    for name, key in (("WhiteTemp", "temperature"), ("WhiteTint", "tint"), ("BloomIntensity", "bloom"),
                      ("BloomThreshold", "bloomThreshold"), ("VignetteIntensity", "vignette"),
                      ("AmbientOcclusionIntensity", "occlusion"), ("AutoExposureBias", "exposure"),
                      ("ColorCorrectionShadowsMax", "shadowsMax"), ("ColorCorrectionHighlightsMin", "highlightsMin")):
        if name in on:
            out[key] = on[name]
    return out


def _component(pkg, kind):
    found = next((e for e in pkg.exports if pkg.ref_name(e["class"]) == kind), None)
    return pkg.props(found) if found else {}


def _read(lib, file, out, off_too=False):
    """Adds the sun, sky or fog in this file to `out`, unless it has that one already or it is switched off."""
    kind = ("sun" if file.stem.startswith("directional") else "fog" if file.stem.startswith("exponential")
            else "sky" if "skylight" in file.stem else None)
    if not kind or out[kind] or not file.is_file():
        return
    try:
        pkg = models.Package(file)
        if kind == "sun":
            light = _component(pkg, "DirectionalLightComponent")
            if off_too or _on(light):
                out["sun"] = {"color": linear(light.get("LightColor", (255, 255, 255))),
                              "intensity": light.get("Intensity", 3.14)}
        elif kind == "fog":
            fog = _component(pkg, "ExponentialHeightFogComponent")
            if off_too or _on(fog):
                out["fog"] = {"color": list(fog.get("FogInscatteringColor", (0.45, 0.64, 1.0))[:3]),
                              "density": fog.get("FogDensity", 0.02),
                              "start": fog.get("StartDistance", 0.0) / 100}
        elif off_too or _on(_component(pkg, "PostProcessComponent")):
            values = _defaults(lib, pkg)
            out["sky"] = {"color": list(values.get("SkylightColor", (1.0, 1.0, 1.0))[:3]),
                          "intensity": values.get("SkylightIntensity", 1.0)}
            out["post"] = _post(values.get("PostProcessSettings") or {})
        if out[kind]:
            out["files"].append(file.stem)
    except Exception:                        # one unreadable setting must not hide the rest
        pass


def _night_grade(lib, ocean):
    """What the game's night camera modifier changes about the picture."""
    pkg = models.Package(lib.content / "Actors" / "Night" / "BP_CameraModifier_Night.uasset")
    values = _defaults(lib, pkg)
    return _post(values.get("NightOceansPostProcessSettings" if ocean else "NightPostProcessSettings") or {})


def _night(lib, name, folder, day):
    """The level's night: lights of its own if it has them, otherwise the day's under the night grade."""
    if name in OWN_NIGHT:
        lights, layer = OWN_NIGHT[name]
        own = {"sun": None, "sky": None, "fog": None, "post": None, "files": []}
        for stem in ("directionallight", "exponentialheightfog", "bp_skylightpostprocessvolume"):
            _read(lib, folder / f"{stem}{lights}.uasset", own, off_too=True)   # off until the game wants them
        if own["sun"] and own["sky"]:
            return {**own, "own": True, "layer": layer}
    try:
        grade = _night_grade(lib, name in OCEAN_LEVELS)
    except Exception:
        return None
    post = day["post"] or {"wheels": {}}
    wheels = {region: {**post["wheels"].get(region, {}), **grade["wheels"].get(region, {})}
              for region in {*post["wheels"], *grade["wheels"]}}
    return {**day, "post": {**post, **grade, "wheels": wheels}, "own": False}


def level(lib, names):
    """The sun, sky and fog of the first level among `names` that has any, with its night, or None."""
    for name in names:
        folder = lib.content / "Decor" / "Generated" / name.lower() / "light"
        if not folder.is_dir():
            continue
        out = {"level": name.lower(), "sun": None, "sky": None, "fog": None, "post": None, "files": []}
        for file in sorted(folder.glob("*.uasset")):
            _read(lib, file, out)
        if out["files"]:
            if name.lower() in DAY_LAYER:
                out["layer"] = DAY_LAYER[name.lower()]
            return {**out, "night": _night(lib, name.lower(), folder, out)}
    return None


def kelvin(temperature):
    """The colour of a glowing body at this temperature, as amounts of light."""
    import math
    t = min(max(temperature, 1000), 12000) / 100
    red = 255 if t <= 66 else 329.7 * (t - 60) ** -0.1332
    green = 99.47 * math.log(t) - 161.12 if t <= 66 else 288.12 * (t - 60) ** -0.0755
    blue = 255 if t >= 66 else 0 if t <= 19 else 138.52 * math.log(t - 10) - 305.04
    return linear([min(max(v, 0), 255) for v in (red, green, blue)])


def point(values, spot, position, forward):
    """One torch, lantern or spot light, ready for the viewer."""
    colour = linear(values.get("LightColor", (255, 255, 255, 255)))
    if values.get("bUseTemperature"):
        colour = [c * k for c, k in zip(colour, kelvin(values.get("Temperature", 6500.0)))]
    squared = values.get("bUseInverseSquaredFalloff", True)
    cone = None
    if spot:
        import math
        outer = values.get("OuterConeAngle", 44.0)
        inner = min(values.get("InnerConeAngle", 0.0), outer - 1)
        cone = {"forward": forward, "outer": math.cos(math.radians(outer)), "inner": math.cos(math.radians(inner))}
    return {"position": position, "color": colour, "intensity": values.get("Intensity", 5000.0 if squared else 8.0),
            "radius": values.get("AttenuationRadius", 1000.0) / 100,
            "falloff": None if squared else values.get("LightFalloffExponent", 8.0), "cone": cone}
