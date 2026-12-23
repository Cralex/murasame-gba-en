"""Famicom Mini: The Mysterious Murasame Castle - ROM container helpers."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
import fmlz, fdsimg

SEG2_PTR_HALF = 0x11A     # halfword: segment-2 source = 0x124 + h*4
SEG2_MARKER = 0x124
SEG2_SIZE = 0x17714       # decompressed size (BIOS 0x2000 + disk image)
SEG2_REGION_END = 0x13F84 # stage-2 (emulator core) compressed stream starts here
BIOS_SIZE = 0x2000
ORIG_SHA1 = "0100d4e94c30adf73cd6082b89911dedf723ecd5"

def seg2_offset(rom):
    return SEG2_MARKER + int.from_bytes(rom[SEG2_PTR_HALF:SEG2_PTR_HALF + 2], "little") * 4

def extract(rom):
    """Returns (bios, sides) from the ROM."""
    off = seg2_offset(rom)
    seg, _, _ = fmlz.decompress(rom, off, SEG2_SIZE)
    sides, end = fdsimg.parse(seg[BIOS_SIZE:])
    return seg[:BIOS_SIZE], sides, seg[BIOS_SIZE + end:]

# Unused padding (random bytes) between the emulator core's compressed stream
# (ends at 0x18B67) and the data the emulator reads from 0x280000 on.  Verified
# with a read watch in Mesen: nothing reads 0x18C00-0x27FFFF.
FREE_START, FREE_END = 0x19000, 0x280000

def insert(rom, bios, sides, tail, relocate=True):
    """Rebuild segment 2.  The new stream reuses the original stream's encoding
    wherever the data is unchanged (keeps patches small) and is written to free
    space at FREE_START; the original stream is left in place, unused.
    Returns (new ROM bytes, free bytes left in the target area)."""
    rom = bytearray(rom)
    seg = bios + fdsimg.build(sides) + tail
    assert len(seg) == SEG2_SIZE, "segment size changed: %x" % len(seg)
    old_off = seg2_offset(rom)
    if relocate:
        comp = fmlz.compress_sync(seg, bytes(rom), old_off, SEG2_SIZE)
        off, end = FREE_START, FREE_END
        h = (off - SEG2_MARKER) // 4
        assert SEG2_MARKER + h * 4 == off and h <= 0xFFFF
        rom[SEG2_PTR_HALF:SEG2_PTR_HALF + 2] = h.to_bytes(2, "little")
    else:
        comp = fmlz.compress_optimal(seg)
        off, end = old_off, SEG2_REGION_END
    room = end - off
    if len(comp) > room:
        raise ValueError("compressed segment too large: %d > %d bytes" % (len(comp), room))
    rom[off:off + len(comp)] = comp
    if not relocate:
        rom[off + len(comp):end] = bytes(room - len(comp))
    assert seg2_offset(rom) == off
    assert fmlz.decompress(rom, off, SEG2_SIZE)[0] == seg
    return bytes(rom), room - len(comp)

# Stage 2 (emulator core + its data, unpacked to VRAM at boot).  The system
# message font lives in it.  It is re-encoded in place; the stream may grow
# into the padding up to FREE_START.
STAGE2_OFF, STAGE2_SIZE = SEG2_REGION_END, 0x82EC

def extract_stage2(rom):
    return fmlz.decompress(rom, STAGE2_OFF, STAGE2_SIZE)[0]

def insert_stage2(rom, data, orig_rom):
    assert len(data) == STAGE2_SIZE
    rom = bytearray(rom)
    comp = fmlz.compress_sync(data, bytes(orig_rom), STAGE2_OFF, STAGE2_SIZE)
    room = FREE_START - STAGE2_OFF
    if len(comp) > room:
        raise ValueError("stage 2 too large: %d > %d bytes" % (len(comp), room))
    old_len = fmlz.decompress(orig_rom, STAGE2_OFF, STAGE2_SIZE)[2]
    rom[STAGE2_OFF:STAGE2_OFF + len(comp)] = comp
    assert fmlz.decompress(rom, STAGE2_OFF, STAGE2_SIZE)[0] == data
    return bytes(rom), room - len(comp)
