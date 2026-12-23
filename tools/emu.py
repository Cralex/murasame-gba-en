"""Minimal GBA CPU harness on Unicorn for running unpackers (no PPU/BIOS)."""
import os, sys
from unicorn import *
from unicorn.arm_const import *

ROM = os.environ.get("MURASAME_ROM", "murasame.gba")

class GBA:
    def __init__(self, rom=ROM):
        self.rom = open(rom, "rb").read() if isinstance(rom, str) else rom
        u = self.u = Uc(UC_ARCH_ARM, UC_MODE_ARM)
        import ctypes
        self.ewram = ctypes.create_string_buffer(0x40000)
        self.iwram = ctypes.create_string_buffer(0x8000)
        for i in range(0x1000000 // 0x40000):
            u.mem_map_ptr(0x02000000 + i * 0x40000, 0x40000, UC_PROT_ALL, ctypes.addressof(self.ewram))
        for i in range(0x1000000 // 0x8000):
            u.mem_map_ptr(0x03000000 + i * 0x8000, 0x8000, UC_PROT_ALL, ctypes.addressof(self.iwram))
        for base, size in [(0x04000000, 0x1000),
                           (0x05000000, 0x400), (0x06000000, 0x18000), (0x07000000, 0x400),
                           (0x08000000, 0x2000000), (0x0E000000, 0x10000), (0, 0x4000), (0x0D000000, 0x1000000)]:
            u.mem_map(base, size)
        u.mem_write(0x0D000000, b'\x01\x00' * 0x800)  # EEPROM stub: always ready
        u.mem_write(0x08000000, self.rom)
        u.hook_add(UC_HOOK_MEM_WRITE, self.io_write, begin=0x04000000, end=0x04000FFF)

    def io_write(self, u, access, addr, size, value, _):
        # DMA control registers: 0x040000B0 + n*12, CNT_H at +0x0A (or 32-bit write at +8)
        for n in range(4):
            cnt = 0x040000B8 + n * 12
            if addr == cnt and size == 4:
                ctrl = value >> 16; count = value & 0xFFFF
            elif addr == cnt + 2 and size == 2:
                ctrl = value; count = int.from_bytes(u.mem_read(cnt, 2), "little")
            else:
                continue
            if not ctrl & 0x8000:
                return
            src = int.from_bytes(u.mem_read(cnt - 8, 4), "little")
            dst = int.from_bytes(u.mem_read(cnt - 4, 4), "little")
            w = 4 if ctrl & 0x400 else 2
            count = count or (0x10000 if n == 3 else 0x4000)
            dmode = (ctrl >> 5) & 3; smode = (ctrl >> 7) & 3
            src &= 0x0FFFFFFF; dst &= 0x0FFFFFFF
            try:
                for i in range(count):
                    s = src + (i * w if smode == 0 else -i * w if smode == 1 else 0)
                    t = dst + (i * w if dmode in (0, 3) else -i * w if dmode == 1 else 0)
                    u.mem_write(t, bytes(u.mem_read(s, w)))
            except UcError as e:
                print("DMA fault", n, hex(src), hex(dst), hex(count), hex(ctrl), e)
            # clear enable after transfer (cheap: schedule by writing after hook isn't possible; ignore)
            return


import struct
from lz77 import decompress as lz77_decompress

class GBARunner(GBA):
    def __init__(self, rom=ROM):
        super().__init__(rom)
        u = self.u
        self.vcount = 0
        self.svc_log = []
        u.hook_add(UC_HOOK_INTR, self.on_intr)
        u.hook_add(UC_HOOK_MEM_READ, self.io_read, begin=0x04000000, end=0x04000FFF)

    def io_read(self, u, access, addr, size, value, _):
        if 0x040000B0 <= addr < 0x040000E0:
            for n in range(4):
                h = 0x040000BA + n * 12
                if addr <= h < addr + size:
                    v = int.from_bytes(u.mem_read(h, 2), "little") & 0x7FFF
                    u.mem_write(h, v.to_bytes(2, "little"))
        if addr in (0x04000004, 0x04000006):
            self.vcount = (self.vcount + 1) % 228
            disp = (1 if 160 <= self.vcount < 227 else 0)
            u.mem_write(0x04000004, struct.pack("<HH", disp, self.vcount))

    def rd32(self, a): return struct.unpack("<I", self.u.mem_read(a, 4))[0]

    def on_intr(self, u, intno, _):
        pc = u.reg_read(UC_ARM_REG_PC)
        thumb = u.reg_read(UC_ARM_REG_CPSR) & 0x20
        if thumb:
            num = u.mem_read(pc - 2, 1)[0]
        else:
            num = u.mem_read(pc - 4, 4)[2]
        r0, r1, r2 = (u.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
        self.svc_log.append((num, pc, r0, r1, r2))
        if num in (0x11, 0x12):
            src = bytes(u.mem_read(r0, 4)); size = int.from_bytes(src[1:4], "little")
            buf = bytes(u.mem_read(r0, min(size * 2 + 64, 0x0A000000 - r0) if r0 >= 0x08000000 else size * 2 + 64))
            out, _ = lz77_decompress(buf, 0)
            u.mem_write(r1, out)
        elif num in (0x0B, 0x0C):
            cnt = r2 & 0x1FFFFF; fixed = r2 & (1 << 24)
            w = 4 if (num == 0x0C or r2 & (1 << 26)) else 2
            if num == 0x0C: cnt = (cnt + 7) & ~7
            if fixed:
                v = bytes(u.mem_read(r0, w)); u.mem_write(r1, v * cnt)
            else:
                u.mem_write(r1, bytes(u.mem_read(r0, cnt * w)))
        elif num == 0x06:
            if r1:
                q = int(r0 if r0 < 2**31 else r0 - 2**32) ; dv = int(r1 if r1 < 2**31 else r1 - 2**32)
                quo = abs(q) // abs(dv) * (1 if (q < 0) == (dv < 0) else -1); rem = q - quo * dv
                u.reg_write(UC_ARM_REG_R0, quo & 0xFFFFFFFF); u.reg_write(UC_ARM_REG_R1, rem & 0xFFFFFFFF)
                u.reg_write(UC_ARM_REG_R3, abs(quo))
        elif num in (0x02, 0x04, 0x05, 0x01, 0x00):
            pass
        else:
            print("unhandled svc", hex(num), hex(pc))
