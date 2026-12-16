"""The pictures of the game's bar along the bottom of the screen, read from the user's own unpacked game."""
import models

BARS = "UI/Materials/HotBar2/"
PICTURES = {
    "left": BARS + "hotbarBackgroundLeft", "middle": BARS + "hotbarBackgroundMiddle",
    "right": BARS + "hotbarBackgroundRight", "big": BARS + "SlotBig/bigslot", "small": BARS + "SlotSmall/smallslot",
    "heart_frame": BARS + "Heart/heart_main", "heart": BARS + "Heart/filled_heart",
    "hexagon": BARS + "SlotArrow/arrow_slot", "chest": BARS + "Icons/v2_icon_inventory",
    "map": BARS + "Icons/v2_icon_map", "emerald": BARS + "Emeralds/icon_emerald",
    "enchant": BARS + "EnchantmentPoints/icon_enchant", "roll_left": BARS + "SlotIndent/hotbar_indentslot_left",
    "roll_middle": BARS + "SlotIndent/hotbar_indentslot_center",
    "roll_right": BARS + "SlotIndent/hotbar_indentslot_right", "roll": BARS + "SlotIndent/rolling_icon",
    "arrow": "UI/Materials/HotBar/arrow", "potion": "UI/Materials/HotBar/potion_empty",
}
_made = {}


def picture(content, name):
    """PNG bytes of one of them, or None if this copy of the game has no such file."""
    name = name.removesuffix(".png")
    if name not in PICTURES:
        return None
    path = content / (PICTURES[name] + ".uasset")
    if path not in _made:
        found = path.is_file() and models.texture_pixels(models.Package(path), as_is=True)
        if not found:
            return None
        _made[path] = models.png(*found)
    return _made[path]
