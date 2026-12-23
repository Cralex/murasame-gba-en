"""Famicom Mini emulator system messages (save notice, sleep, errors...).

ROM layout (FNMJ01):
  0x1814  halfword table: char code -> BG map entry (palette<<12 | tile).
          Codes >= 0x20 map to tile 0x1BC + (c-0x20)//3 with palette 1/2/3,
          which selects bit plane 0/1/2 of the 3-plane font tile.
  0x2818  message table, 8 bytes each: x, y, w, h (box in tiles), u32 pointer.
  strings: 05 dx dy   text origin relative to the box
           06 dx dy   new line: column = line start + dx (signed), row += dy
           01..03     colour: 1 = pink, 2 = white (default), 3 = cyan
           04         cursor marker (takes one cell)
           FF         end
The font is 41 4bpp tiles in the stage-2 blob at offset 0xCD0 (pixel values
8..15; bit 0/1/2 = glyph of plane 1/2/3), copied to VRAM 0x7800 (tile 0x1C0).
"""
import struct

CODE_TABLE = 0x1814
MSG_TABLE, MSG_TABLE_END = 0x2818, 0x29F0
FONT_OFF, FONT_TILES, FONT_FIRST_TILE = 0xCD0, 41, 0x1C0
TILE_BASE = 0x1BC  # code 0x20 -> tile 0x1BC plane 1

def code_glyph(c):
    """(tile, plane 0..2) for char code c, or None for blank tiles before the font."""
    n = c - 0x20
    t, p = TILE_BASE + n // 3, n % 3
    if t < FONT_FIRST_TILE:
        return None
    return t, p

def glyph_bitmap(font, t, p):
    i = t - FONT_FIRST_TILE
    rows = []
    for y in range(8):
        row = []
        for x in range(8):
            b = font[i * 32 + y * 4 + x // 2]
            row.append(((b >> ((x & 1) * 4)) >> p) & 1)
        rows.append(row)
    return rows

def messages(rom):
    out = []
    for a in range(MSG_TABLE, MSG_TABLE_END, 8):
        x, y, w, h = rom[a:a+4]
        ptr = struct.unpack_from("<I", rom, a + 4)[0]
        out.append((a, x, y, w, h, ptr - 0x08000000))
    return out

def parse(rom, off):
    """Yield ops: ('pos',dx,dy) ('nl',dx,dy) ('col',n) ('ch',code); stops at FF. Returns end offset."""
    ops = []
    p = off
    while True:
        c = rom[p]
        if c == 0xFF:
            return ops, p + 1
        if c == 0x05:
            ops.append(("pos", rom[p+1], rom[p+2])); p += 3
        elif c == 0x06:
            dx = rom[p+1] - 256 if rom[p+1] > 127 else rom[p+1]
            ops.append(("nl", dx, rom[p+2])); p += 3
        elif c < 0x20:
            ops.append(("col", c)); p += 1
        else:
            ops.append(("ch", c)); p += 1

def layout(ops, x0=0, y0=0):
    """[(col,row,code,colour)] for a parsed message."""
    cells = []; col = row = start = 0; colour = 0
    for op in ops:
        if op[0] == "pos":
            col = start = x0 + op[1]; row = y0 + op[2]
        elif op[0] == "nl":
            start += op[1]; col = start; row += op[2]
        elif op[0] == "col":
            if op[1] == 4:  # cursor marker: occupies a cell
                cells.append((col, row, None, 4)); col += 1
            else:
                colour = op[1]
        else:
            cells.append((col, row, op[1], colour)); col += 1
    return cells

# Original glyphs, codes 0x2C..0xA6 (0x20 = space; 0x21..0x2B are blank tiles).
JP_GLYPHS = ("むゝへ▶のに74・?ヘFや21っ"
             "めあレルりPひなふちムぞせケうん"
             "ホンAサもワわろれよまハテタコこ"
             "クえイアTSRLEC+をはとてた"
             "すしさくきかおい゜モフスょカシエ"
             "ラ━ら゛ゅーるつけュッリメニトセ"
             "ヤェチみャキ┌─│╤╧◎ほゆ✚H"
             "ナヒWVオ、ィウマョヨ")
JP_GLYPHS = JP_GLYPHS.replace("ゝ", "、", 1)

def decode_jp(ops):
    out = []
    for op in ops:
        if op[0] == "ch":
            c = op[1]
            out.append(" " if c < 0x2C else JP_GLYPHS[c - 0x2C])
        elif op[0] == "nl":
            out.append("/")
        elif op[0] == "col":
            out.append("{%d}" % op[1])
    return "".join(out)


# ------------------------------------------------------------------ English

SCREEN_COLS = 30
SPACE = 0x20
BAR = 0x7D          # the long dash used around menu titles
CURSOR = 0x04
# glyphs of the original font that the English text keeps using
BOLD = {"A": 0x4E, "C": 0x65, "E": 0x64, "F": 0x37, "H": 0x9B, "L": 0x63, "P": 0x41,
        "R": 0x62, "S": 0x61, "T": 0x60, "V": 0x9F, "W": 0x9E, "1": 0x3A, "2": 0x39,
        "4": 0x33, "7": 0x32, "+": 0x66, "?": 0x35}
KEEP = set(BOLD.values()) | {BAR, 0x2F, 0x34, 0x92, 0x93, 0x94, 0x95, 0x96, 0x97, 0x9A}
FIRST_CODE, LAST_CODE = 0x2C, 0xA6

def load_font(path):
    glyphs = {}; cur = None
    for line in open(path, encoding="utf-8"):
        line = line.rstrip("\n")
        if line.startswith("#") and cur is None or not line.strip():
            if not line.strip(): cur = None
            continue
        if line.startswith("== "):
            cur = line[3:]; glyphs[cur] = []; continue
        glyphs[cur].append(line)
    out = {}
    for ch, rows in glyphs.items():
        assert len(ch) == 1 and len(rows) <= 8, ch
        bm = [[0] * 8 for _ in range(8)]
        for y, r in enumerate(rows):
            for x, v in enumerate(r):
                if v == "#":
                    assert 1 + x < 8, ch
                    bm[y][1 + x] = 1
        out[ch] = bm
    return out

def assign_codes(glyphs):
    free = [c for c in range(FIRST_CODE, LAST_CODE + 1) if c not in KEEP]
    chars = sorted(glyphs)
    if len(chars) > len(free):
        raise ValueError("font has %d glyphs, only %d codes free" % (len(chars), len(free)))
    return dict(zip(chars, free))

def build_font(orig, glyphs, codes):
    """New font tiles: kept codes keep their original glyph, English glyphs go in the
    freed codes, every other code is blanked."""
    bitmaps = {}
    for c in range(FIRST_CODE, LAST_CODE + 1):
        if c in KEEP:
            bitmaps[c] = glyph_bitmap(orig, *code_glyph(c))
    for ch, c in codes.items():
        bitmaps[c] = glyphs[ch]
    out = bytearray()
    for i in range(FONT_TILES):
        t = FONT_FIRST_TILE + i
        px = [[8] * 8 for _ in range(8)]
        for p in range(3):
            c = 0x20 + (t - TILE_BASE) * 3 + p
            bm = bitmaps.get(c)
            if bm:
                for y in range(8):
                    for x in range(8):
                        if bm[y][x]: px[y][x] |= 1 << p
        for y in range(8):
            for x in range(0, 8, 2):
                out.append(px[y][x] | (px[y][x + 1] << 4))
    return bytes(out)

def encode_text(text, codes):
    """Markup -> (bytes, visible cells)."""
    out = bytearray(); cells = 0; bold = False; i = 0
    while i < len(text):
        ch = text[i]
        if ch == "{":
            n = int(text[i + 1]); assert text[i + 2] == "}" and 1 <= n <= 4
            out.append(n); cells += n == 4; i += 3; continue
        if ch == "<": bold = True; i += 1; continue
        if ch == ">": bold = False; i += 1; continue
        if ch == " ": out.append(SPACE)
        elif ch == "━": out.append(BAR)
        elif bold: out.append(BOLD[ch])
        else:
            if ch not in codes:
                raise ValueError("no glyph for %r in %r" % (ch, text))
            out.append(codes[ch])
        cells += 1; i += 1
    return bytes(out), cells

def encode_message(box, spec, codes):
    """Returns the string bytes for one message (05/06 positioning, FF end)."""
    x, y, w, h = box
    out = bytearray(); prev = None
    for col, row, text in spec["lines"]:
        data, cells = encode_text(text, codes)
        if spec.get("pad", 0) > cells:
            data += bytes([SPACE]) * (spec["pad"] - cells); cells = spec["pad"]
        if col == "c":
            col = (w - cells) // 2 if w else (SCREEN_COLS - cells) // 2 - x
        if w:
            assert 1 <= col and col + cells <= w - 1 and (spec.get("overlay") or 1 <= row <= h - 2), \
                "%r does not fit box %r (col %d, %d cells)" % (text, box, col, cells)
        else:
            assert x + col >= 0 and x + col + cells <= SCREEN_COLS, text
        if prev is None:
            assert col >= 0 and row >= 0
            out += bytes([0x05, col, row])
        else:
            dc, dr = col - prev[0], row - prev[1]
            assert -128 <= dc < 128 and 0 <= dr < 256
            out += bytes([0x06, dc & 0xFF, dr])
        out += data; prev = (col, row)
    return bytes(out) + b"\xff"
