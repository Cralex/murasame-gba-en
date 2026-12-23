"""Minimal IPS and BPS patch writers (and a BPS applier for self-checks)."""
import zlib

def make_ips(src, dst):
    assert len(src) == len(dst)
    out = bytearray(b"PATCH")
    i, n = 0, len(dst)
    while i < n:
        if src[i] == dst[i]:
            i += 1; continue
        j = i
        # extend the record while bytes differ, bridging short equal gaps
        while j < n and j - i < 0xFFFF:
            if src[j] != dst[j]:
                j += 1
            else:
                k = j
                while k < n and src[k] == dst[k] and k - j < 6:
                    k += 1
                if k < n and k - j < 6 and src[k] != dst[k]:
                    j = k
                else:
                    break
        j = min(j, i + 0xFFFF)
        if i == 0x454F46:  # "EOF" marker clash: start one byte earlier
            i -= 1
        out += i.to_bytes(3, "big") + (j - i).to_bytes(2, "big") + dst[i:j]
        i = j
    out += b"EOF"
    return bytes(out)

def _vint(n):
    out = bytearray()
    while True:
        x = n & 0x7F; n >>= 7
        if n == 0:
            out.append(0x80 | x); return bytes(out)
        out.append(x); n -= 1

def make_bps(src, dst, metadata=b"", index_limit=0x80000, key=8, min_copy=12):
    """BPS writer using SourceRead, SourceCopy (for moved data) and TargetRead."""
    out = bytearray(b"BPS1") + _vint(len(src)) + _vint(len(dst)) + _vint(len(metadata)) + metadata
    index = {}
    for p in range(0, min(len(src), index_limit) - key):
        index.setdefault(src[p:p + key], []).append(p)
    n = len(dst); i = 0; lit = bytearray(); src_rel = 0
    def flush():
        nonlocal lit
        if lit:
            out.extend(_vint((len(lit) - 1) << 2 | 1)); out.extend(lit); lit = bytearray()
    while i < n:
        # same-offset run
        j = i
        while j < n and j < len(src) and src[j] == dst[j]: j += 1
        if j - i >= 4:
            flush(); out.extend(_vint((j - i - 1) << 2 | 0)); i = j; continue
        # moved data
        best_l = best_p = 0
        for p in index.get(dst[i:i + key], ())[-64:]:
            l = 0
            while i + l < n and p + l < len(src) and src[p + l] == dst[i + l]: l += 1
            if l > best_l: best_l, best_p = l, p
        if best_l >= min_copy:
            flush()
            rel = best_p - src_rel
            out.extend(_vint((best_l - 1) << 2 | 2)); out.extend(_vint((abs(rel) << 1) | (1 if rel < 0 else 0)))
            src_rel = best_p + best_l; i += best_l; continue
        lit.append(dst[i]); i += 1
    flush()
    out += zlib.crc32(src).to_bytes(4, "little") + zlib.crc32(dst).to_bytes(4, "little")
    out += zlib.crc32(out).to_bytes(4, "little")
    return bytes(out)

def apply_bps(src, patch):
    assert patch[:4] == b"BPS1"
    p = 4
    def rd():
        nonlocal p
        data, shift = 0, 1
        while True:
            x = patch[p]; p += 1
            data += (x & 0x7F) * shift
            if x & 0x80: return data
            shift <<= 7; data += shift
    ssize, tsize, msize = rd(), rd(), rd(); p += msize
    out = bytearray(); srel = trel = 0
    end = len(patch) - 12
    while p < end:
        d = rd(); cmd, ln = d & 3, (d >> 2) + 1
        if cmd == 0:
            out += src[len(out):len(out) + ln]
        elif cmd == 1:
            out += patch[p:p + ln]; p += ln
        elif cmd == 2:
            o = rd(); srel += (-1 if o & 1 else 1) * (o >> 1)
            out += src[srel:srel + ln]; srel += ln
        else:
            o = rd(); trel += (-1 if o & 1 else 1) * (o >> 1)
            for _ in range(ln): out.append(out[trel]); trel += 1
    assert zlib.crc32(src) == int.from_bytes(patch[end:end+4], "little"), "source CRC mismatch"
    assert zlib.crc32(out) == int.from_bytes(patch[end+4:end+8], "little"), "target CRC mismatch"
    return bytes(out)

def apply_ips(src, patch):
    out = bytearray(src); p = 5
    while patch[p:p+3] != b"EOF":
        off = int.from_bytes(patch[p:p+3], "big"); size = int.from_bytes(patch[p+3:p+5], "big"); p += 5
        if size == 0:
            rl = int.from_bytes(patch[p:p+2], "big"); out[off:off+rl] = patch[p+2:p+3] * rl; p += 3
        else:
            out[off:off+size] = patch[p:p+size]; p += size
    return bytes(out)
