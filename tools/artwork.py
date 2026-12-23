"""Generate app artwork from the original transparent stickers."""

from pathlib import Path
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter

root = Path(__file__).resolve().parents[1]
assets = root / "src" / "assets"
assets.mkdir(exist_ok=True)


def reactions():
    trio = Image.open(root / "Pixel Cat Emoji Trio.png").convert("RGBA")
    alpha = trio.getchannel("A")
    # The stickers overlap horizontally. Select each connected silhouette
    # and preserve its original soft alpha edge rather than cropping thirds.
    for name, seed in (("thinking", (310, 50)), ("happy", (710, 190)), ("rainy", (1490, 70))):
        mask = alpha.point(lambda a: 255 if a > 110 else 0)
        ImageDraw.floodfill(mask, seed, 128)
        mask = mask.point(lambda a: 255 if a == 128 else 0)
        box = mask.getbbox()
        if not box or box[2] - box[0] < 400:
            raise ValueError(f"Could not isolate {name} in the original trio.")
        bounds = (box[0] - 4, box[1] - 4, box[2] + 4, box[3] + 4)
        face = trio.crop(bounds)
        outline = mask.crop(bounds).filter(ImageFilter.MaxFilter(7))
        face.putalpha(ImageChops.multiply(face.getchannel("A"), outline))
        face.thumbnail((320, 320), Image.Resampling.LANCZOS)
        face.save(assets / f"{name}.png", optimize=True)


reactions()
if "--faces-only" in sys.argv:
    sys.exit(0)

cat = Image.open(root / "Pixel Art Genius Cat Sticker.png").convert("RGBA")
cat.thumbnail((512, 512), Image.Resampling.LANCZOS)
cat.save(assets / "cat.png", optimize=True)

# Keep the glasses legible at taskbar size by using a tighter face crop.
tile = Image.new("RGBA", (512, 512))
ImageDraw.Draw(tile).rounded_rectangle((0, 0, 511, 511), 120, fill="#FFD164")
face = cat.crop((38, 76, 474, 512)).resize((512, 512), Image.Resampling.LANCZOS)
tile.alpha_composite(face, (0, 10))
tile.save(assets / "icon.png", optimize=True)
tile.save(root / "FocusCatch.ico", sizes=[(n, n) for n in (16, 20, 24, 32, 40, 48, 64, 128, 256)])

# Pixel glints flank the lightbulb in the focus view.
scene = Image.new("RGBA", (960, 512))
scene.alpha_composite(cat, (224, 0))
draw = ImageDraw.Draw(scene)
for x, y, step in [(131, 243, 12), (244, 116, 6), (208, 368, 5),
                   (748, 128, 10), (826, 274, 6), (740, 380, 4)]:
    for i, width in enumerate((1, 1, 3, 5, 3, 1, 1)):
        left = x - width * step // 2
        top = y + (i - 3) * step
        draw.rectangle((left, top, left + width * step - 1, top + step - 1), fill="#FFD164")
scene.save(assets / "focus.png", optimize=True)
