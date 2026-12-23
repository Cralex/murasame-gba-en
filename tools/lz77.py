"""GBA BIOS LZ77 (type 0x10) compression helpers."""

def decompress(data, off=0):
    """Decompress a GBA LZ77 stream at data[off]. Returns (bytes, compressed_length)."""
    if data[off] != 0x10:
        raise ValueError("not LZ77")
    size = int.from_bytes(data[off+1:off+4], "little")
    out = bytearray()
    p = off + 4
    while len(out) < size:
        flags = data[p]; p += 1
        for bit in range(8):
            if len(out) >= size:
                break
            if flags & (0x80 >> bit):
                b1, b2 = data[p], data[p+1]; p += 2
                length = (b1 >> 4) + 3
                disp = ((b1 & 0xF) << 8 | b2) + 1
                if disp > len(out):
                    raise ValueError("bad backref")
                for _ in range(length):
                    out.append(out[-disp])
            else:
                out.append(data[p]); p += 1
    return bytes(out[:size]), p - off


def compress(data, vram_safe=True):
    """Compress to GBA LZ77. vram_safe avoids displacement 1 (needed for VRAM targets)."""
    out = bytearray([0x10]) + len(data).to_bytes(3, "little")
    i, n = 0, len(data)
    min_disp = 2 if vram_safe else 1
    while i < n:
        flag_pos = len(out); out.append(0); flags = 0
        for bit in range(8):
            if i >= n:
                break
            best_len, best_disp = 0, 0
            start = max(0, i - 0x1000)
            maxlen = min(18, n - i)
            for j in range(i - min_disp, start - 1, -1):
                l = 0
                while l < maxlen and data[j + l] == data[i + l]:
                    l += 1
                if l > best_len:
                    best_len, best_disp = l, i - j
                    if l == maxlen:
                        break
            if best_len >= 3:
                flags |= 0x80 >> bit
                d = best_disp - 1
                out.append(((best_len - 3) << 4) | (d >> 8)); out.append(d & 0xFF)
                i += best_len
            else:
                out.append(data[i]); i += 1
        out[flag_pos] = flags
    while len(out) % 4:
        out.append(0)
    return bytes(out)
