"""6502 disassembler for extracted FDS files. usage: d6502.py file load_addr start_addr length"""
import sys, capstone
f, load, start, n = sys.argv[1], int(sys.argv[2], 16), int(sys.argv[3], 16), int(sys.argv[4], 16)
d = open(f, "rb").read()
md = capstone.Cs(capstone.CS_ARCH_MOS65XX, capstone.CS_MODE_MOS65XX_6502)
md.skipdata = True
for i in md.disasm(d[start - load:start - load + n], start):
    print("%04X: %-9s %-5s %s" % (i.address, i.bytes.hex(), i.mnemonic, i.op_str))
