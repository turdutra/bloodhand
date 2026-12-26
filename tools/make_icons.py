"""Makes every icon from assets/bloodhand-logo.png and writes them to app/icons.blood. Needs Pillow."""
import base64, io, pathlib
from PIL import Image

root = pathlib.Path(__file__).resolve().parent.parent
src = Image.open(root / "assets/bloodhand-logo.png").convert("RGBA")
# The drawing has faint specks around it: drop nearly transparent pixels, then crop to the hand.
src.putalpha(src.getchannel("A").point(lambda v: 0 if v < 40 else v))
src = src.crop(src.getchannel("A").getbbox())

def place(size, share, ground=None, tint=None):
    """The hand, `share` of the square high, centred. `tint` paints its shape in one colour."""
    s = size * share / max(src.size)
    hand = src.resize((round(src.width * s), round(src.height * s)), Image.LANCZOS)
    if tint:
        flat = Image.new("RGBA", hand.size, tint + (0,)); flat.putalpha(hand.getchannel("A")); hand = flat
    im = Image.new("RGBA", (size, size), ground + (255,) if ground else (0, 0, 0, 0))
    im.alpha_composite(hand, ((size - hand.width) // 2, (size - hand.height) // 2))
    return im.convert("RGB") if ground else im

def b64(im):
    out = io.BytesIO(); im.save(out, "PNG", optimize=True); return base64.b64encode(out.getvalue()).decode()

WHITE, BONE = (255, 255, 255), (246, 239, 238)
icons = {
    "ICON_32": place(32, 0.94, WHITE), "ICON_192": place(192, 0.8, WHITE), "ICON_512": place(512, 0.8, WHITE),
    # Android cuts this one to a circle or other shape; only the middle 80% is sure to show.
    "ICON_MASKABLE_512": place(512, 0.62, WHITE),
    "ICON_MONOCHROME_512": place(512, 0.62, tint=WHITE), "ICON_HAND": place(256, 1, tint=BONE),
}
text = "/// Written by tools/make_icons.py from assets/bloodhand-logo.png.\nnamespace app\n\n"
text += "\n".join(f'pub const {k}: str = "{b64(v)}"' for k, v in icons.items()) + "\n"
(root / "app/icons.blood").write_text(text)
if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        sheet = Image.new("RGB", (1560, 540), (18, 13, 13)); x = 10
        for k in ("ICON_512", "ICON_MASKABLE_512", "ICON_HAND", "ICON_32"):
            im = icons[k].convert("RGBA")
            if k == "ICON_HAND":
                g = Image.new("RGBA", im.size, (144, 0, 0, 255)); g.alpha_composite(im); im = g
            sheet.paste(im.convert("RGB"), (x, 14)); x += im.width + 10
        sheet.save(sys.argv[1])
