"""Generate the English title logo: CHR tiles + nametable cells.

The logo is drawn black (colour 1) on the red sky (colour 0) like the original.
"THE MYSTERIOUS" uses recoloured copies of the game's own letter tiles; the big
words are rendered from a brush-like font and thresholded to 1 bpp.
"""
import os
from PIL import Image, ImageDraw, ImageFont

FONT = "/System/Library/Fonts/Supplemental/Trattatello.ttf"

def render_word(text, cap, font=FONT, thresh=110, tracking=0):
    f = ImageFont.truetype(font, int(cap * 1.6))
    # render each glyph separately to control tracking
    glyphs = []
    for ch in text:
        im = Image.new("L", (cap * 3, cap * 3), 0)
        ImageDraw.Draw(im).text((cap // 2, cap // 4), ch, font=f, fill=255)
        glyphs.append(im)
    # measure common cap box from "M"
    ref = Image.new("L", (cap * 3, cap * 3), 0)
    ImageDraw.Draw(ref).text((cap // 2, cap // 4), "MH", font=f, fill=255)
    bb = ref.getbbox(); top, bottom = bb[1], bb[3]
    scale = cap / (bottom - top)
    parts = []
    for ch, im in zip(text, glyphs):
        if ch == " ":
            parts.append(Image.new("L", (max(2, cap // 3), cap), 0)); continue
        gb = im.getbbox()
        g = im.crop((gb[0], top, gb[2], bottom))
        g = g.resize((max(1, round(g.width * scale)), cap), Image.LANCZOS)
        parts.append(g.point(lambda v: 255 if v > thresh else 0))
    w = sum(p.width for p in parts) + tracking * (len(parts) - 1)
    out = Image.new("L", (w, cap), 0); x = 0
    for p in parts:
        out.paste(p, (x, 0)); x += p.width + tracking
    return out

def tile_of(img, tx, ty):
    """2bpp NES tile (16 bytes) from a 1bpp 'L' image region; set pixels -> colour 1."""
    lo = bytearray(8)
    for y in range(8):
        b = 0
        for x in range(8):
            px = img.getpixel((tx * 8 + x, ty * 8 + y)) if (tx * 8 + x < img.width and ty * 8 + y < img.height) else 0
            b = (b << 1) | (1 if px else 0)
        lo[y] = b
    return bytes(lo) + bytes(8)

def letter_tiles(chr_data, text, bg_base=0x1000):
    """Recolour the game's font tiles (glyph = colour 2 on colour 3) to colour 1 on colour 0."""
    out = []
    for ch in text:
        if ch == " ":
            out.append(None); continue
        idx = ord(ch) - 55 if ch.isalpha() else int(ch)
        o = bg_base + idx * 16
        lo, hi = chr_data[o:o+8], chr_data[o+8:o+16]
        glyph = bytes(h & ~l & 0xFF for l, h in zip(lo, hi))  # colour 2 = hi only
        out.append(glyph + bytes(8))
    return out

ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "logo")

def brush_path(text):
    return os.path.join(ASSETS, text.replace(" ", "_") + ".png")

def brush_image(text, p, bake=False):
    """1bpp canvas (rows*8 high) for a brush word: assets/logo/<TEXT>.png if present,
    otherwise rendered from the font (bake=True re-renders and saves it)."""
    path = brush_path(text)
    if os.path.exists(path) and not bake:
        return Image.open(path).convert("L")
    img = render_word(text, p["cap"], tracking=p.get("tracking", 0))
    canvas = Image.new("L", (img.width + p.get("dx", 0), p["rows"] * 8), 0)
    canvas.paste(img, (p.get("dx", 0), p.get("dy", 0)))
    canvas = canvas.point(lambda v: 255 if v else 0).convert("1")
    if bake:
        os.makedirs(ASSETS, exist_ok=True)
        canvas.save(path)
    return canvas.convert("L")

def width_tiles(kind, text, p):
    return len(text) if kind == "font" else (brush_image(text, p).width + 7) // 8

def build(chr_data, layout):
    """layout: list of (kind, text, row, col, params). Returns (canvas_tiles dict (row,col)->16B)."""
    cells = {}
    for kind, text, row, col, p in layout:
        if kind == "font":
            for i, t in enumerate(letter_tiles(chr_data, text)):
                if t: cells[(row, col + i)] = t
        else:
            canvas = brush_image(text, p)
            for ty in range(canvas.height // 8):
                for tx in range((canvas.width + 7) // 8):
                    t = tile_of(canvas, tx, ty)
                    if any(t): cells[(row + ty, col + tx)] = t
    return cells

if __name__ == "__main__":
    # python3 tools/logo.py --bake : re-render assets/logo/*.png from the font
    import sys
    layout = eval(open(os.path.join(os.path.dirname(ASSETS), "logo_layout.py")).read())
    for kind, text, row, col, p in layout:
        if kind == "brush":
            brush_image(text, p, bake="--bake" in sys.argv)
            print(brush_path(text))
