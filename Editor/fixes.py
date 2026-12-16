"""The devkit's own fixes to the game. Every mod built with it goes through these, so all of them behave the same.

No game files are kept with the devkit: a fix takes what it needs from the builder's own extracted content.

The fire. The game draws no fire block, and maps borrowed from other levels showed no fire in the camp (tried in
game). "devkit_fire" is built as copies of the camp's own tower brazier, inside the camp's map.

Not fixed yet (the game's own drawing of the block is the gap; each needs a placed object or a UE4SS script):
    enchanting table: no book        pistons: no head        fire block: not drawn
    redstone wire: stays dark        glass panes: only an outline (the texture pack's picture)

Scripts are not built yet. When they are, fixes written in Lua belong here too.
"""
FIRE = "piece:PPExtended/devkit_fire"
CAMP = ("Lobby", "lobby001")                    # the only map with a brazier of its own to copy


def take_fires(group, tile_id, copies):
    """The copies that are not fires, and where the fires go. A fire is not a piece in the built mod."""
    fires = [copy["pos"] for copy in copies.values() if copy["of"].partition("#")[0] == FIRE]
    rest = {key: copy for key, copy in copies.items() if copy["of"].partition("#")[0] != FIRE}
    if fires and (group, tile_id) != CAMP:
        raise ValueError(f"devkit_fire only works in the camp for now: remove it from {tile_id}")
    return rest, fires
