"""Render every system message of a ROM to PNG contact sheets (offline preview).

usage: sysmsg_preview.py ROM OUTPREFIX   -> OUTPREFIX_0.png, OUTPREFIX_1.png, ...
"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
import sysmsg as M, rom as R
from PIL import Image, ImageDraw

COLS = {1: (255, 80, 120), 2: (255, 255, 255), 3: (120, 200, 255), 0: (255, 255, 255)}

def main(path, prefix, per_row=3, rows_per_sheet=3, Z=2):
    rom = open(path, "rb").read()
    font = R.extract_stage2(rom)[M.FONT_OFF:M.FONT_OFF + M.FONT_TILES * 32]
    seen = {}
    for a, x, y, w, h, off in M.messages(rom):
        seen.setdefault(off, (a, x, y, w, h))
    keys = sorted(seen)
    CW, CH = 31 * 8 * Z, 21 * 8 * Z
    per = per_row * rows_per_sheet
    for s in range(0, len(keys), per):
        chunk = keys[s:s + per]
        img = Image.new("RGB", (per_row * CW, ((len(chunk) + per_row - 1) // per_row) * CH), (40, 40, 40))
        d = ImageDraw.Draw(img)
        for k, off in enumerate(chunk):
            a, x, y, w, h = seen[off]
            ops, _ = M.parse(rom, off)
            X0, Y0 = (k % per_row) * CW, (k // per_row) * CH
            d.rectangle([X0, Y0, X0 + 30 * 8 * Z, Y0 + 20 * 8 * Z], fill=(0, 0, 30))
            if w:
                d.rectangle([X0 + x * 8 * Z, Y0 + y * 8 * Z, X0 + (x + w) * 8 * Z - 1, Y0 + (y + h) * 8 * Z - 1], outline=(80, 80, 160))
            for col, row, c, clr in M.layout(ops, x, y):
                if c is None:  # cursor
                    d.polygon([(X0 + col * 8 * Z + 2, Y0 + row * 8 * Z + 2), (X0 + col * 8 * Z + 2, Y0 + row * 8 * Z + 13), (X0 + col * 8 * Z + 12, Y0 + row * 8 * Z + 7)], fill=(255, 200, 0))
                    continue
                g = M.code_glyph(c)
                if not g: continue
                bm = M.glyph_bitmap(font, *g)
                for yy in range(8):
                    for xx in range(8):
                        if bm[yy][xx]:
                            px, py = X0 + (col * 8 + xx) * Z, Y0 + (row * 8 + yy) * Z
                            d.rectangle([px, py, px + Z - 1, py + Z - 1], fill=COLS.get(clr, (255, 255, 255)))
            d.text((X0 + 2, Y0 + CH - 14), "%x @%x" % (off, a), fill=(255, 255, 0))
        out = "%s_%d.png" % (prefix, s // per)
        img.save(out); print(out)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
