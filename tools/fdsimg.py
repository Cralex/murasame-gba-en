"""Parse/build the stripped FDS disk image used by the Famicom Mini emulator.

Per side: 01 + 9 bytes disk info, 02 + file count, then per file
03 num id addr(LE16) size(LE16) type, 04 + data[size].
"""

def parse(d):
    sides = []; p = 0
    while p < len(d) and d[p] in (0, 1):
        if d[p] == 0:
            if p + 1 < len(d) and d[p+1] == 1 and sides:
                sides[-1]["sep"] = True; p += 1
            else:
                break
        side = {"info": d[p:p+10], "files": []}; p += 10
        assert d[p] == 2; count = d[p+1]; p += 2
        side["count"] = count
        while p < len(d) and d[p] == 3:
            num, fid = d[p+1], d[p+2]
            addr = int.from_bytes(d[p+3:p+5], "little"); size = int.from_bytes(d[p+5:p+7], "little")
            typ = d[p+7]; p += 8
            assert d[p] == 4; p += 1
            side["files"].append({"num": num, "id": fid, "addr": addr, "size": size, "type": typ,
                                  "off": p, "data": bytearray(d[p:p+size])})
            p += size
        sides.append(side)
    return sides, p

def build(sides):
    out = bytearray()
    for s in sides:
        out += s["info"]; out += bytes([2, s["count"]])
        for f in s["files"]:
            out += bytes([3, f["num"], f["id"]]) + f["addr"].to_bytes(2, "little") + len(f["data"]).to_bytes(2, "little") + bytes([f["type"], 4]) + f["data"]
        if s.get("sep"):
            out.append(0)
    return bytes(out)


def to_fds(sides, boot_code=0x0F, header=True):
    """Convert to a standard .fds image (fwNES header optional) for analysis in NES emulators."""
    out = bytearray()
    if header:
        out += b"FDS\x1a" + bytes([len(sides)]) + bytes(11)
    for s in sides:
        info = s["info"]
        blk = bytearray([1]) + b"*NINTENDO-HVC*" + bytes([0x01]) + info[1:5] + info[5:9] + bytes([0x00, boot_code])
        blk += bytes([0xFF] * 5) + bytes([0x61, 0x02, 0x21]) + bytes([0x49, 0x61, 0x00, 0x00, 0x02, 0x00, 0x00, 0x00, 0x00, 0x00])
        blk += bytes([0x61, 0x02, 0x21]) + bytes(56 - len(blk) - 3) if len(blk) < 53 else b""
        blk = blk[:56].ljust(56, b"\x00")
        side = bytearray(blk) + bytes([2, s["count"]])
        for f in s["files"]:
            name = ("F%02d_ID%02X" % (f["num"], f["id"])).encode()[:8].ljust(8, b" ")
            side += bytes([3, f["num"], f["id"]]) + name + f["addr"].to_bytes(2, "little") + len(f["data"]).to_bytes(2, "little") + bytes([f["type"]])
            side += bytes([4]) + f["data"]
        assert len(side) <= 65500, len(side)
        out += side.ljust(65500, b"\x00")
    return bytes(out)
