"""Famicom Mini custom LZ codec (the ring-buffer unpacker in the boot stub).

Stream: flag byte, MSB first; bit 1 = literal byte, bit 0 = back-reference.
Back-reference: b0, b1 (+ b2 if b0 < 0x10).
  distance = ((b0 & 0x0F) << 8 | b1) + 1          (1..4096)
  length   = (b0 >> 4) + 2           if b0 >= 0x10  (3..17)
           = b2 + 0x10 + 2           if b0 <  0x10  (18..273)
The unpacker streams through a 0x2000-byte buffer and only writes out when the
buffer fills, so the stream must decode to at least max(0x2000, round_up(size, 0x1000))
bytes; bytes past `size` are discarded.
"""

def padded_len(size):
    return max(0x2000, (size + 0xFFF) & ~0xFFF)

def decompress(data, off, size):
    """Decode `size` useful bytes. Returns (out, consumed_for_useful, consumed_total)."""
    target = padded_len(size)
    out = bytearray(); p = off; useful_end = None
    while len(out) < target:
        flags = data[p]; p += 1
        for bit in range(8):
            if len(out) >= target: break
            if flags & (0x80 >> bit):
                out.append(data[p]); p += 1
            else:
                b0, b1 = data[p], data[p + 1]; p += 2
                if b0 >= 0x10:
                    length = (b0 >> 4) + 2
                else:
                    length = data[p] + 0x12; p += 1
                dist = ((b0 & 0xF) << 8 | b1) + 1
                for _ in range(length):
                    out.append(out[-dist])
            if useful_end is None and len(out) >= size:
                useful_end = p
    return bytes(out[:size]), useful_end - off, p - off


def compress(data):
    """Greedy+lazy LZ compressor producing a stream the unpacker accepts.
    Pads the input with zeros to padded_len(len(data))."""
    src = bytes(data) + bytes(padded_len(len(data)) - len(data))
    n = len(src)
    # hash chains over 3-byte prefixes
    head = {}
    prev = [-1] * n
    def insert(i):
        if i + 3 <= n:
            k = src[i:i+3]
            prev[i] = head.get(k, -1)
            head[k] = i
    def best_match(i):
        if i + 3 > n: return 0, 0
        k = src[i:i+3]; j = head.get(k, -1)
        best_l, best_d = 0, 0
        maxlen = min(273, n - i)
        tries = 0
        while j >= 0 and i - j <= 4096 and tries < 256:
            l = 3
            while l < maxlen and src[j + l] == src[i + l]:
                l += 1
            if l > best_l:
                best_l, best_d = l, i - j
                if l == maxlen: break
            j = prev[j]; tries += 1
        return best_l, best_d
    out = bytearray()
    i = 0
    items = []
    inserted = 0
    while i < n:
        while inserted < i: insert(inserted); inserted += 1
        l, d = best_match(i)
        if l >= 3:
            # lazy: check if next position gives a notably longer match
            insert(i); inserted = i + 1
            l2, d2 = best_match(i + 1) if i + 1 < n else (0, 0)
            if l2 > l + 1:
                items.append(("L", src[i])); i += 1
                continue
            items.append(("M", l, d)); i += l
        else:
            items.append(("L", src[i])); i += 1
    for k in range(0, len(items), 8):
        grp = items[k:k+8]; flags = 0; body = bytearray()
        for bit, it in enumerate(grp):
            if it[0] == "L":
                flags |= 0x80 >> bit; body.append(it[1])
            else:
                _, l, d = it; d -= 1
                if l <= 17:
                    body += bytes([((l - 2) << 4) | (d >> 8), d & 0xFF])
                else:
                    body += bytes([d >> 8, d & 0xFF, l - 0x12])
        out.append(flags); out += body
    return bytes(out)


def compress_optimal(data, max_tries=1024):
    """Optimal-parse compressor (minimises bit cost) for the unpacker format."""
    src = bytes(data) + bytes(padded_len(len(data)) - len(data))
    n = len(src)
    # longest match (and its distance) at every position, via hash chains over 3-byte keys
    head = {}
    prev = [-1] * n
    mlen = [0] * n
    mdist = [0] * n
    for i in range(n):
        if i + 3 <= n:
            k = src[i:i+3]
            j = head.get(k, -1)
            best_l = best_d = 0
            maxlen = min(273, n - i)
            tries = 0
            while j >= 0 and i - j <= 4096 and tries < max_tries:
                if src[j + best_l] == src[i + best_l] if best_l < maxlen else False:
                    l = 0
                    while l < maxlen and src[j + l] == src[i + l]:
                        l += 1
                    if l > best_l:
                        best_l, best_d = l, i - j
                        if l == maxlen:
                            break
                j = prev[j]; tries += 1
            if best_l >= 3:
                mlen[i], mdist[i] = best_l, best_d
            prev[i] = head.get(k, -1)
            head[k] = i
    INF = float("inf")
    cost = [INF] * (n + 1); cost[n] = 0
    choice = [0] * (n + 1)  # 0 = literal, else match length
    for i in range(n - 1, -1, -1):
        best = 9 + cost[i + 1]; bl = 0
        M = mlen[i]
        if M >= 3:
            for l in range(3, min(17, M) + 1):
                c = 17 + cost[i + l]
                if c < best: best, bl = c, l
            for l in range(18, M + 1):
                c = 25 + cost[i + l]
                if c < best: best, bl = c, l
        cost[i] = best; choice[i] = bl
    items = []
    i = 0
    while i < n:
        l = choice[i]
        if l:
            items.append(("M", l, mdist[i])); i += l
        else:
            items.append(("L", src[i])); i += 1
    out = bytearray()
    for k in range(0, len(items), 8):
        grp = items[k:k+8]; flags = 0; body = bytearray()
        for bit, it in enumerate(grp):
            if it[0] == "L":
                flags |= 0x80 >> bit; body.append(it[1])
            else:
                _, l, d = it; d -= 1
                if l <= 17:
                    body += bytes([((l - 2) << 4) | (d >> 8), d & 0xFF])
                else:
                    body += bytes([d >> 8, d & 0xFF, l - 0x12])
        out.append(flags); out += body
    return bytes(out)


# ------------------------------------------------------------------ sync-preserving encoder

def parse_tokens(data, off, size):
    """Tokenise an existing stream. Returns list of dicts with output pos, length, dist
    (0 for literal), encoded bytes, token index, and flag-group compressed offsets."""
    target = padded_len(size)
    toks = []; pos = 0; p = off
    groups = []  # (compressed start offset of flag byte, first token index)
    out = bytearray()
    while pos < target:
        flags = data[p]; gstart = p; p += 1
        groups.append((gstart - off, len(toks)))
        for bit in range(8):
            if pos >= target: break
            t0 = p
            if flags & (0x80 >> bit):
                out.append(data[p]); p += 1
                toks.append({"pos": pos, "len": 1, "dist": 0})
            else:
                b0, b1 = data[p], data[p + 1]; p += 2
                if b0 >= 0x10:
                    L = (b0 >> 4) + 2
                else:
                    L = data[p] + 0x12; p += 1
                d = ((b0 & 0xF) << 8 | b1) + 1
                for _ in range(L): out.append(out[-d])
                toks.append({"pos": pos, "len": L, "dist": d})
            pos += toks[-1]["len"]
    return toks, groups, p - off, bytes(out)

def _encode_items(items):
    out = bytearray()
    for k in range(0, len(items), 8):
        grp = items[k:k+8]; flags = 0; body = bytearray()
        for bit, (L, d, lit) in enumerate(grp):
            if d == 0:
                flags |= 0x80 >> bit; body.append(lit)
            else:
                dd = d - 1
                if L <= 17:
                    body += bytes([((L - 2) << 4) | (dd >> 8), dd & 0xFF])
                else:
                    body += bytes([dd >> 8, dd & 0xFF, L - 0x12])
        out.append(flags); out += body
    return bytes(out)

def _parse_range(src, s, e, max_tries=1024):
    """Optimal parse of src[s:e] with history src[:s]; returns items (len, dist, literal)."""
    n = e
    head = {}; prev = {}
    lo = max(0, s - 4096)
    for i in range(lo, s):
        if i + 3 <= len(src):
            k = src[i:i+3]; prev[i] = head.get(k, -1); head[k] = i
    mlen = {}; mdist = {}
    for i in range(s, e):
        best_l = best_d = 0
        if i + 3 <= e:
            k = src[i:i+3]; j = head.get(k, -1); tries = 0
            maxlen = min(273, e - i)
            while j >= 0 and i - j <= 4096 and tries < max_tries:
                l = 0
                while l < maxlen and src[j + l] == src[i + l]: l += 1
                if l > best_l:
                    best_l, best_d = l, i - j
                    if l == maxlen: break
                j = prev.get(j, -1); tries += 1
            prev[i] = head.get(k, -1); head[k] = i
        mlen[i], mdist[i] = (best_l, best_d) if best_l >= 3 else (0, 0)
    INF = float("inf")
    cost = {e: 0}; choice = {}
    for i in range(e - 1, s - 1, -1):
        best = 9 + cost[i + 1]; bl = 0
        M = mlen[i]
        for l in range(3, min(17, M) + 1):
            c = 17 + cost[i + l]
            if c < best: best, bl = c, l
        for l in range(18, M + 1):
            c = 25 + cost[i + l]
            if c < best: best, bl = c, l
        cost[i] = best; choice[i] = bl
    items = []; i = s
    while i < e:
        l = choice[i]
        if l: items.append((l, mdist[i], None)); i += l
        else: items.append((1, 0, src[i])); i += 1
    return items

def _pad_items(items, src, s, mult=8):
    """Split tokens until len(items) % mult == 0 (keeps the decoded output identical)."""
    items = list(items)
    while len(items) % mult:
        need = mult - len(items) % mult
        pos = s; done = False
        # walk to find a splittable match (prefer the last one)
        positions = []
        for it in items:
            positions.append(pos); pos += it[0]
        for idx in range(len(items) - 1, -1, -1):
            L, d, lit = items[idx]
            if d == 0: continue
            q = positions[idx]
            if L >= 6:
                items[idx:idx+1] = [(3, d, None), (L - 3, d, None)]; done = True; break
            if L >= 4:
                items[idx:idx+1] = [(1, 0, src[q]), (L - 1, d, None)]; done = True; break
            if L == 3 and need >= 2:
                items[idx:idx+1] = [(1, 0, src[q]), (1, 0, src[q+1]), (1, 0, src[q+2])]; done = True; break
        if not done:
            return None
    return items

def compress_sync(new_data, old_rom, old_off, size):
    """Encode new_data reusing whole flag groups of the original stream wherever they
    still decode to the same bytes, so that a binary diff against the original ROM stays
    small.  Returns compressed bytes."""
    toks, groups, _, old_out = parse_tokens(old_rom, old_off, size)
    target = padded_len(size)
    new = bytes(new_data) + bytes(target - len(new_data))
    old = old_out[:target]
    same = bytearray(1 if a == b else 0 for a, b in zip(new, old))
    # prefix sums for fast range checks
    ps = [0]
    for v in same: ps.append(ps[-1] + v)
    def clean(a, b): return b <= target and ps[b] - ps[a] == b - a
    ok = []
    for t in toks:
        q, L, d = t["pos"], t["len"], t["dist"]
        good = clean(q, q + L) and (d == 0 or clean(q - d, q - d + L))
        ok.append(good)
    ng = len(groups)
    gend_tok = [groups[i + 1][1] if i + 1 < ng else len(toks) for i in range(ng)]
    gok = [all(ok[groups[i][1]:gend_tok[i]]) and gend_tok[i] - groups[i][1] == 8 for i in range(ng)]
    comp_starts = [g[0] for g in groups] + [None]
    out = bytearray(); i = 0
    while i < ng:
        if gok[i]:
            j = i
            while j < ng and gok[j]: j += 1
            a = groups[i][0]
            b = groups[j][0] if j < ng else None
            seg = old_rom[old_off + a: old_off + b] if b is not None else None
            if seg is None:  # trailing run up to stream end: re-encode to be safe
                break
            out += seg; i = j
        else:
            j = i
            while j < ng and not gok[j]: j += 1
            while True:
                s = toks[groups[i][1]]["pos"]
                e = toks[groups[j][1]]["pos"] if j < ng else target
                items = _pad_items(_parse_range(new, s, e), new, s)
                if items is not None or j >= ng: break
                j += 1  # absorb the next group and retry
            if items is None:  # final partial group needs no padding
                items = _parse_range(new, s, e)
            out += _encode_items(items); i = j
    else:
        i = ng
    if i < ng:  # re-encode trailing groups
        s = toks[groups[i][1]]["pos"]
        out += _encode_items(_parse_range(new, s, target))
    return bytes(out)
