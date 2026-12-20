"""A test: give a map its own name, story text, objective text and loading picture, in place of Creeper Woods'.

While your map is installed, picking Creeper Woods starts your map, so changing what Creeper Woods is called is
enough to name it. The result is a .pak of its own: take it out and Creeper Woods looks as it did.

    python make.py <DevKit folder> <out.pak> [~mods folder] [picture.png]

It reads your own extracted game files and packs changed copies of them. Nothing of the game's is kept in the kit.
"""
import io
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.append(str(Path(__file__).resolve().parents[2] / "Editor"))
import maplook

NAME = "My Arena"
STORY_TITLE = "A Place of Our Own"
STORY = "Nobody has set foot here before. The way out is on the far side."
SIZE = maplook.SIZE


def dxt1(picture):
    """The picture as the DXT1 blocks of a 1920x1080 loading picture."""
    stored = io.BytesIO()
    picture.convert("RGBA").resize(maplook.SIZE).save(stored, "DDS", pixel_format="DXT1")
    return stored.getvalue()[128:]


def drawn():
    """A placeholder picture: a night sky, hills and the map's name."""
    image = Image.new("RGB", SIZE)
    draw = ImageDraw.Draw(image)
    for y in range(SIZE[1]):
        t = y / SIZE[1]
        draw.line([(0, y), (SIZE[0], y)], fill=(int(20 + 120 * t), int(14 + 40 * t), int(60 + 40 * t)))
    for x, y in [(180, 120), (420, 260), (700, 90), (1010, 200), (1330, 110), (1600, 300), (1780, 80)]:
        draw.rectangle([x, y, x + 8, y + 8], fill=(255, 244, 200))
    for base, colour, step in [(760, (38, 70, 62), 160), (880, (24, 46, 42), 120)]:
        for i, x in enumerate(range(0, SIZE[0], step)):
            draw.rectangle([x, base - (i * 37 % 140), x + step, SIZE[1]], fill=colour)
    font = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 190)
    draw.text((SIZE[0] // 2, 400), NAME.upper(), font=font, anchor="mm", fill=(255, 215, 120),
              stroke_width=8, stroke_fill=(30, 16, 12))
    return image


def build(kit, out, mods=None, picture=None):
    from edits import write_pak
    content = kit / "Game files" / "Dungeons" / "Content"
    look = {"name": NAME, "story_title": STORY_TITLE, "story": STORY, "finish": "Reach the far side"}
    pixels = dxt1(Image.open(picture) if picture else drawn())
    files, based = maplook.files(content, mods, look, pixels, skip=(out.name,))
    print("building on the text in", based or "the game")
    write_pak(out, files)
    return files


if __name__ == "__main__":
    mods = Path(sys.argv[3]) if len(sys.argv) > 3 else None
    made = build(Path(sys.argv[1]), Path(sys.argv[2]), mods, sys.argv[4] if len(sys.argv) > 4 else None)
    print("\n".join(sorted(made)))
