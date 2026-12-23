"""Text encodings and NES PPU-update list helpers for Murasame.

Two fonts are used by the game:
  * the title/menu font (side A CHR): 0-9 = $00-$09, A-Z = $0A-$23
  * the in-game font (side B CHR at $07C0): digits $00-$09 and a reduced
    alphabet (no B, F, Q, W, Z).
"""

MENU_SPACE = 0xFC

def menu(s):
    out = bytearray()
    for ch in s:
        if ch == " ":
            out.append(MENU_SPACE)
        elif ch.isdigit():
            out.append(int(ch))
        elif "A" <= ch <= "Z":
            out.append(0x0A + ord(ch) - 65)
        elif ch == ".":
            out.append(0x25)
        else:
            raise ValueError("menu font has no %r" % ch)
    return bytes(out)

INGAME = {"A": 0x0A, "E": 0x0B, "N": 0x0C, "P": 0x0D, "S": 0x0E, "T": 0x0F, "V": 0x10,
          "X": 0x11, "L": 0x12, "C": 0x13, "G": 0x14, "D": 0x16, "H": 0x17, "J": 0x18,
          "K": 0x19, "M": 0x1A, "O": 0x1B, "R": 0x1C, "U": 0x1D, "Y": 0x1E, "I": 0x1F,
          ".": 0x24}

def ingame(s, space=0xFC):
    out = bytearray()
    for ch in s:
        if ch == " ":
            out.append(space)
        elif ch.isdigit():
            out.append(int(ch))
        elif ch in INGAME:
            out.append(INGAME[ch])
        else:
            raise ValueError("in-game font has no %r (missing: B F Q W Z)" % ch)
    return bytes(out)

def nt(row, col, table=0x2000):
    return table + row * 32 + col

def entry(addr, data):
    """Horizontal run of tiles."""
    assert 1 <= len(data) <= 63
    return bytes([addr >> 8, addr & 0xFF, len(data)]) + bytes(data)

def repeat(addr, tile, count, vertical=False):
    assert 1 <= count <= 63
    return bytes([addr >> 8, addr & 0xFF, 0x40 | count | (0x80 if vertical else 0), tile])

def walk(data, off):
    """Yield (offset, addr, flags, payload) for a list starting at off; stops at $FF."""
    p = off
    while data[p] != 0xFF:
        hi, lo, ln = data[p], data[p + 1], data[p + 2]
        n = (ln & 0x3F) or 64
        size = 1 if ln & 0x40 else n
        yield p, (hi << 8) | lo, ln, bytes(data[p + 3:p + 3 + size])
        p += 3 + size
    return p
