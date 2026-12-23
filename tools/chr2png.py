"""Render NES 2bpp CHR data to a PNG sheet (16 tiles per row), with grid labels."""
import sys
from PIL import Image, ImageDraw

def render(data, scale=3, cols=16, base_index=0):
    n = len(data) // 16; rows = (n + cols - 1) // cols
    pal = [(0, 0, 0), (90, 90, 255), (255, 160, 60), (255, 255, 255)]
    img = Image.new("RGB", (cols * 8, rows * 8))
    px = img.load()
    for t in range(n):
        tx, ty = (t % cols) * 8, (t // cols) * 8
        for y in range(8):
            lo, hi = data[t*16 + y], data[t*16 + 8 + y]
            for x in range(8):
                c = ((lo >> (7 - x)) & 1) | (((hi >> (7 - x)) & 1) << 1)
                px[tx + x, ty + y] = pal[c]
    img = img.resize((cols * 8 * scale, rows * 8 * scale), Image.NEAREST)
    # add labels margin
    lab = Image.new("RGB", (img.width + 40, img.height + 20), (40, 40, 40))
    lab.paste(img, (40, 20)); d = ImageDraw.Draw(lab)
    for c in range(cols): d.text((40 + c * 8 * scale + 6, 4), "%X" % c, fill=(255, 255, 0))
    for r in range(rows): d.text((2, 20 + r * 8 * scale + 6), "%03X" % (base_index + r * cols), fill=(255, 255, 0))
    return lab

if __name__ == "__main__":
    data = open(sys.argv[1], "rb").read()
    off = int(sys.argv[3], 16) if len(sys.argv) > 3 else 0
    ln = int(sys.argv[4], 16) if len(sys.argv) > 4 else len(data) - off
    render(data[off:off+ln]).save(sys.argv[2])
