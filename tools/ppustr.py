"""Find NES PPU-update string lists (hi lo len data... FF) and decode with Murasame's font."""
import sys, glob, os
T = {i: str(i) for i in range(10)}
for i in range(26): T[0x0A + i] = chr(65 + i)
T[0x24] = "©"; T[0x25] = "."; T[0xFC] = " "
for i, k in enumerate("イテレウトンエナオクコフサノッシマョセヌタヤロ"):
    T[0x26 + i] = k
T[0x47] = "゛"; T[0x48] = "゜"

def dec(bs):
    return "".join(T.get(b, "{%02X}" % b) for b in bs)

def scan(d, need_kana=True):
    res = []
    i = 0
    while i < len(d) - 3:
        hi, lo, ln = d[i], d[i+1], d[i+2]
        n = ln & 0x3F
        if 0x20 <= hi <= 0x2B and n and not (ln & 0x40) and i + 3 + n <= len(d):
            data = d[i+3:i+3+n]
            if sum(1 for b in data if b in T) >= n * 0.9 and (not need_kana or any(0x26 <= b <= 0x3C for b in data)):
                res.append((i, (hi << 8) | lo, ln, data))
                i += 3 + n; continue
        i += 1
    return res

if __name__ == "__main__":
    for f in sorted(glob.glob(sys.argv[1] + "/*.bin")):
        d = open(f, "rb").read()
        for off, addr, ln, data in scan(d):
            print("%-26s %05x  $%04x %s%2d  %s" % (os.path.basename(f), off, addr, "V" if ln & 0x80 else " ", ln & 0x3F, dec(data)))
