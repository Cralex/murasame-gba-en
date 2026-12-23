import sys, os
sys.path.insert(0, os.path.dirname(__file__))
import logo, ntrender
from PIL import Image

LOGO_TILE_IDS = list(range(0x50, 0xAC)) + [0xE4, 0xE5]
CASTLE_CELLS = {(11, c) for c in range(24, 32)} | {(12, c) for c in range(24, 32)}

def place(ppu, layout, center=(4, 23)):
    ppu = bytearray(ppu)
    chr_data = bytes(ppu[:0x2000])
    # auto-centre each item between columns center[0]..center[1]-1
    lay = []
    for kind, text, row, col, p in layout:
        if col is None:
            if kind == "font": w = len(text)
            else: w = (logo.render_word(text, p["cap"], tracking=p.get("tracking", 0)).width + p.get("dx", 0) + 7) // 8
            col = center[0] + (center[1] - center[0] - w) // 2
        lay.append((kind, text, row, col, p))
    cells = logo.build(chr_data, lay)
    # clear old logo
    for r in range(8, 14):
        for c in range(0, 32):
            if (r, c) not in CASTLE_CELLS and ppu[0x2000 + r * 32 + c] in set(LOGO_TILE_IDS) | {0x9f}:
                ppu[0x2000 + r * 32 + c] = 0xFC
    uniq = {}
    for k in sorted(cells):
        t = cells[k]
        if t not in uniq:
            uniq[t] = LOGO_TILE_IDS[len(uniq)] if len(uniq) < len(LOGO_TILE_IDS) else None
    for t, i in uniq.items():
        if i is not None: ppu[0x1000 + i * 16:0x1000 + i * 16 + 16] = t
    for (r, c), t in cells.items():
        assert (r, c) not in CASTLE_CELLS, (r, c)
        ppu[0x2000 + r * 32 + c] = uniq[t] if uniq[t] is not None else 0xFF
    return bytes(ppu), cells, uniq, lay

if __name__ == "__main__":
    ppu = open(sys.argv[1], "rb").read()
    layout = eval(open(sys.argv[3]).read())
    new, cells, uniq, lay = place(ppu, layout)
    print("unique tiles:", len(uniq), "of", len(LOGO_TILE_IDS))
    rows = {}
    for (r, c) in cells: rows.setdefault(r, []).append(c)
    ext = {r: (min(v), max(v)) for r, v in sorted(rows.items())}
    print(ext)
    nbytes = sum(3 + b - a + 1 for a, b in ext.values()) + (3 + 4) + (3 + 5)
    print("list bytes:", nbytes, "budget 125")
    img = ntrender.render(new, 0, 0, 32, 30, scale=2)
    img.save(sys.argv[2])
