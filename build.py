#!/usr/bin/env python3
"""Build the English translation of Famicom Mini: Nazo no Murasame-jou (FNMJ01).

usage: python3 build.py "Famicom Mini - Nazo no Murasame-jou (Japan).gba" [--out build/]

Produces build/murasame_en.gba and the BPS patch build/murasame_en.bps.
"""
import argparse, hashlib, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))
import rom as R
import text as T
import patchfmt

# ---------------------------------------------------------------- helpers

def file_of(sides, side, num):
    f = sides[side]["files"][num]
    assert f["num"] == num
    return f

def put(f, addr, data):
    """Write bytes into a disk file at CPU/PPU address `addr`."""
    o = addr - f["addr"]
    assert 0 <= o and o + len(data) <= len(f["data"]), (hex(addr), len(data))
    f["data"][o:o + len(data)] = data

def get(f, addr, n):
    o = addr - f["addr"]
    return bytes(f["data"][o:o + n])

def expect(f, addr, data):
    got = get(f, addr, len(data))
    if got != bytes(data):
        raise SystemExit("unexpected data at $%04X: %s (expected %s)" % (addr, got.hex(), bytes(data).hex()))

def set_ppu_list_ptr(main, idx, addr):
    put(main, 0x6000 + idx * 2, addr.to_bytes(2, "little"))

def free_check(f, addr, n, fill=0xFF):
    if get(f, addr, n) != bytes([fill]) * n:
        raise SystemExit("free space at $%04X is not free" % addr)

# ---------------------------------------------------------------- disk files
# side 0: 1 = CHR (title/menu), 4 = main program $6000-$BB7F, 5 = menu/title module $BB80
# side 1: 0 = in-game CHR at $07C0, 25 = final castle module $BB80 (contains the ending)

def patch_title_logo(sides):
    import logo
    chr_f = file_of(sides, 0, 1)
    menu_f = file_of(sides, 0, 5)
    layout = eval(open(os.path.join(HERE, "assets", "logo_layout.py")).read())
    chr_data = bytes(chr_f["data"])
    lay = []
    for kind, txt, row, col, p in layout:  # centre between columns 4 and 22
        if col is None:
            w = logo.width_tiles(kind, txt, p)
            col = 4 + (19 - w) // 2
        lay.append((kind, txt, row, col, p))
    cells = logo.build(chr_data, lay)
    tile_ids = list(range(0x50, 0xAC))
    uniq = {}
    for k in sorted(cells):
        if cells[k] not in uniq:
            if len(uniq) >= len(tile_ids):
                raise SystemExit("logo needs too many tiles")
            uniq[cells[k]] = tile_ids[len(uniq)]
    for t, i in uniq.items():
        put(chr_f, 0x1000 + i * 16, t)
    # rebuild the logo part of the title list ($BC5A-$BCD6, 125 bytes); the rest
    # of the list (castle silhouette, copyright) is untouched.
    start, end = 0xBC5A, 0xBCD7
    expect(menu_f, start, bytes.fromhex("21040450fc585d"))
    expect(menu_f, end, bytes.fromhex("215903d5d7e7"))
    rows = {}
    for (r, c), t in cells.items():
        rows.setdefault(r, {})[c] = uniq[t]
    out = bytearray()
    for r in sorted(rows):
        cs = rows[r]; a, b = min(cs), max(cs)
        out += T.entry(T.nt(r, a), [cs.get(c, 0xFC) for c in range(a, b + 1)])
    # castle silhouette cells that shared rows 11/12 with the old logo
    out += T.entry(T.nt(11, 24), bytes.fromhex("d2d6ffd8"))
    out += T.entry(T.nt(12, 24), bytes.fromhex("d3ffffd9da"))
    room = end - start
    if len(out) > room:
        raise SystemExit("logo list too long: %d > %d" % (len(out), room))
    while len(out) < room:  # pad with harmless writes of blank sky tiles
        n = min(room - len(out) - 3, 63)
        if n < 1:
            raise SystemExit("cannot pad logo list")
        out += T.entry(T.nt(0, 0), bytes([0xFC] * n))
    put(menu_f, start, bytes(out))
    return len(uniq)

def patch_menus(sides):
    main = file_of(sides, 0, 4)
    menu_f = file_of(sides, 0, 5)
    # originals: list $12 at $BB80 (file select), $2A at $BBD3 (name entry:
    # alphabet + header + frame), $1C at $BC47 (erase header)
    expect(main, 0x6000 + 0x12 * 2, (0xBB80).to_bytes(2, "little"))
    expect(main, 0x6000 + 0x2A * 2, (0xBBD3).to_bytes(2, "little"))
    expect(main, 0x6000 + 0x1C * 2, (0xBC47).to_bytes(2, "little"))
    expect(menu_f, 0xBB80, bytes.fromhex("2248082d362cfc2a293c2f"))

    old12 = list(T.walk(menu_f["data"], 0xBB80 - menu_f["addr"]))
    old2a = list(T.walk(menu_f["data"], 0xBBD3 - menu_f["addr"]))

    # file select: three options at column 8, rows 18/20/22 inside the frame
    l12 = bytearray()
    l12 += T.entry(T.nt(18, 8), T.menu("REGISTER NAME"))
    l12 += T.entry(T.nt(20, 8), T.menu("ERASE NAME"))
    l12 += T.entry(T.nt(22, 8), T.menu("PLAY WITHOUT NAME"))
    for off, addr, ln, payload in old12[3:]:   # frame + NAME/SCORE, unchanged
        l12 += bytes([addr >> 8, addr & 0xFF, ln]) + payload
    l12.append(0xFF)

    # name entry: alphabet (unchanged), header, frame
    l2a = bytearray()
    for off, addr, ln, payload in old2a:
        if addr == 0x206B:   # " ナマエ トウロク " centred on the rule at row 3, cols 4-26
            l2a += T.entry(T.nt(3, 8), T.menu(" REGISTER NAME "))
        else:
            l2a += bytes([addr >> 8, addr & 0xFF, ln]) + payload
    l2a.append(0xFF)

    # erase screen header: rule at row 4 cols 4-27
    l1c = T.repeat(T.nt(4, 4), 0x40, 24) + T.entry(T.nt(4, 10), T.menu(" ERASE NAME ")) + b"\xFF"

    block, block_len = 0xBB80, 0xBC5A - 0xBB80
    tail = 0xC6CB
    free_check(menu_f, tail, 0xC720 - tail)
    data = l12 + l2a
    if len(data) > block_len:
        raise SystemExit("menu lists too long: %d > %d" % (len(data), block_len))
    data += bytes([0xFF]) * (block_len - len(data))
    put(menu_f, block, data)
    put(menu_f, tail, l1c)
    set_ppu_list_ptr(main, 0x12, block)
    set_ppu_list_ptr(main, 0x2A, block + len(l12))
    set_ppu_list_ptr(main, 0x1C, tail)

def patch_castle_names(sides):
    """'AOSAME JOH' -> 'AOSAME CASTLE' etc.

    The original routine at $B7A4 copies a fixed 13-byte name from a table at
    $B75E (offsets at $B79F) into the PPU buffer.  It is moved unchanged to free
    space at $BB34 except for the name length (16) and the table addresses; $B7A4
    becomes a JMP.  The 16-byte names live in the old table and old code area,
    around the JMP."""
    main = file_of(sides, 0, 4)
    old_code = bytes.fromhex("a9218d0103a98e8d0203a90d8d0303a55b4aa8be9fb7a000bd5eb7"
                             "990403e8c8c00dd0f4a9ff8d1103a90885db60")
    expect(main, 0xB7A4, old_code)
    expect(main, 0xB75E, T.ingame("AOSAME JOH"))
    free_check(main, 0xBB34, len(old_code))

    L = 16
    names = ["AOSAME", "AKASAME", "RYOKUSAME", "MOMOSAME", "MURASAME"]
    BASE = 0xB75E
    slots = [0xB75E, 0xB76E, 0xB77E, 0xB78E, 0xB7A7]   # $B7A4-$B7A6 holds the JMP
    OFFS = 0xB7A7 + L
    for n, a in zip(names, slots):
        txt = (n + " CASTLE").ljust(L)
        put(main, a, T.ingame(txt))
    put(main, OFFS, bytes(a - BASE for a in slots))
    end = OFFS + len(slots)
    # the old routine's final RTS ($B7D1) is also the target of a BNE in the
    # routine that follows it ($B7D6), so it must stay.
    RTS_ADDR = 0xB7A4 + len(old_code) - 1
    expect(main, 0xB7D2, bytes.fromhex("a55ac903d0f9"))
    assert end <= RTS_ADDR
    put(main, 0xB79E, bytes([0xFF]) * (0xB7A4 - 0xB79E))
    put(main, end, bytes([0xEA]) * (RTS_ADDR - end) + b"\x60")

    NEW = 0xBB34
    code = bytearray(old_code)
    code[11] = L                                  # LDA #$0D -> #$10 (length)
    code[20:22] = OFFS.to_bytes(2, "little")      # LDX $B79F,Y -> OFFS,Y
    code[25:27] = BASE.to_bytes(2, "little")      # LDA $B75E,X (unchanged base)
    code[33] = L                                  # CPY #$0D -> #$10
    code[39:41] = (0x0304 + L).to_bytes(2, "little")  # STA $0311 -> $0314
    put(main, NEW, bytes(code))
    put(main, 0xB7A4, bytes([0x4C, NEW & 0xFF, NEW >> 8]))

def patch_ending(sides):
    """'フタタビ ヘイワガ…' ("peace once again...") -> 'PEACE ONCE AGAIN...'."""
    main = file_of(sides, 0, 4)
    fin = file_of(sides, 1, 25)
    expect(main, 0x6000 + 0x2D * 2, (0xC370).to_bytes(2, "little"))
    expect(fin, 0xC370, bytes.fromhex("22ab0e2c31312d21ff2e322f30212424 24ff".replace(" ", "")))
    msg = T.ingame("PEACE ONCE AGAIN...", space=0xFF)
    new = T.entry(T.nt(21, 16 - (len(msg) + 1) // 2), msg) + b"\xFF"
    NEW = 0xC5E1
    free_check(fin, NEW, len(new))
    put(fin, NEW, new)
    set_ppu_list_ptr(main, 0x2D, NEW)

def tile2bpp(rows):
    lo = bytearray(8); hi = bytearray(8)
    for y, r in enumerate(rows):
        for x, ch in enumerate(r):
            v = int(ch)
            lo[y] |= (v & 1) << (7 - x); hi[y] |= (v >> 1) << (7 - x)
    return bytes(lo + hi)

def patch_hud(sides):
    """HUD icons: 時 (time) -> clock, 力 (power) -> P."""
    chr_f = file_of(sides, 1, 0)
    clock = tile2bpp(["33222233",
                      "32332323",
                      "23332332",
                      "23332332",
                      "23332222",
                      "23333332",
                      "32333323",
                      "33222233"])
    power = tile2bpp(["11111133",
                      "11333313",
                      "11333313",
                      "11333313",
                      "11111133",
                      "11333333",
                      "11333333",
                      "33333333"])
    expect(chr_f, 0x1000 + 0x22 * 16, tile2bpp(["33332333", "22222223", "23232333", "22222222",
                                                 "23233323", "22222222", "33233323", "33323223"]))
    put(chr_f, 0x1000 + 0x22 * 16, clock)
    put(chr_f, 0x1000 + 0x29 * 16, power)

# ---------------------------------------------------------------- system messages
# The emulator's own messages (save notice, pause menu, errors) are not part of
# the NES game: font in the stage-2 blob, strings and table in uncompressed ROM.

STR_START, STR_END = 0x1A10, 0x2810  # message strings (0x2787+ is unused leftovers)

def patch_sysmsg(rom, orig):
    import sysmsg as M
    rom = bytearray(rom)
    glyphs = M.load_font(os.path.join(HERE, "assets", "sysfont.txt"))
    codes = M.assign_codes(glyphs)
    stage2 = bytearray(R.extract_stage2(orig))
    old_font = bytes(stage2[M.FONT_OFF:M.FONT_OFF + M.FONT_TILES * 32])
    stage2[M.FONT_OFF:M.FONT_OFF + M.FONT_TILES * 32] = M.build_font(old_font, glyphs, codes)
    defs = eval(open(os.path.join(HERE, "assets", "sysmsg_en.py"), encoding="utf-8").read())
    blob = bytearray(); placed = {}
    for a, x, y, w, h, off in M.messages(orig):
        if not STR_START <= off < STR_END:
            raise SystemExit("message %x outside the string area" % off)
        if off not in placed:
            if off in defs:
                box = defs[off].get("box", (x, y, w, h))
                data = M.encode_message(box, defs[off], codes)
            else:
                ops, end = M.parse(orig, off)
                if any(op[0] == "ch" for op in ops):
                    raise SystemExit("message %x has no translation" % off)
                box, data = (x, y, w, h), bytes(orig[off:end])
            placed[off] = (STR_START + len(blob), box)
            blob += data
        p, box = placed[off]
        rom[a:a + 4] = bytes(box)
        rom[a + 4:a + 8] = (0x08000000 + p).to_bytes(4, "little")
    unused = set(defs) - set(placed)
    if unused:
        raise SystemExit("translations for unknown messages: %s" % sorted(map(hex, unused)))
    if STR_START + len(blob) > STR_END:
        raise SystemExit("system messages too long: %d > %d bytes" % (len(blob), STR_END - STR_START))
    rom[STR_START:STR_END] = bytes(blob) + b"\xff" * (STR_END - STR_START - len(blob))
    rom, spare = R.insert_stage2(rom, bytes(stage2), orig)
    return rom, len(blob)

# ---------------------------------------------------------------- main

PATCHES = ["logo", "menus", "castle", "ending", "hud", "sysmsg"]

def build(src, skip=()):
    if hashlib.sha1(src).hexdigest() != R.ORIG_SHA1:
        raise SystemExit("input ROM does not match the expected dump (SHA-1 %s)" % R.ORIG_SHA1)
    bios, sides, tail = R.extract(src)
    ntiles = patch_title_logo(sides) if "logo" not in skip else 0
    if "menus" not in skip: patch_menus(sides)
    if "castle" not in skip: patch_castle_names(sides)
    if "ending" not in skip: patch_ending(sides)
    if "hud" not in skip: patch_hud(sides)
    out, spare = R.insert(src, bios, sides, tail)
    msg_bytes = 0
    if "sysmsg" not in skip: out, msg_bytes = patch_sysmsg(out, src)
    return out, {"logo_tiles": ntiles, "spare_bytes": spare, "msg_bytes": msg_bytes}

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("rom")
    ap.add_argument("--out", default=os.path.join(HERE, "build"))
    ap.add_argument("--skip", default="", help="comma-separated patches to leave out (debugging): " + ",".join(PATCHES))
    a = ap.parse_args()
    src = open(a.rom, "rb").read()
    out, info = build(src, [x for x in a.skip.split(",") if x])
    os.makedirs(a.out, exist_ok=True)
    gba = os.path.join(a.out, "murasame_en.gba")
    open(gba, "wb").write(out)
    bps = patchfmt.make_bps(src, out)
    assert patchfmt.apply_bps(src, bps) == out
    open(os.path.join(a.out, "murasame_en.bps"), "wb").write(bps)
    print("patch: %d bytes" % len(bps))
    print("logo tiles: %(logo_tiles)d, system message bytes: %(msg_bytes)d" % info)
    print("wrote", gba)
    print("SHA-1", hashlib.sha1(out).hexdigest())

if __name__ == "__main__":
    main()
