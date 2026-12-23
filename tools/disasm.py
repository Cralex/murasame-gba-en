"""usage: disasm.py a|t OFFSET LEN [BASE [FILE]]  (hex; FILE defaults to $MURASAME_ROM)"""
import os, sys, capstone
d=open(os.environ.get("MURASAME_ROM", "murasame.gba"),"rb").read()
mode=sys.argv[1]; off=int(sys.argv[2],16); n=int(sys.argv[3],16)
base=int(sys.argv[4],16) if len(sys.argv)>4 else 0x08000000
src=d if len(sys.argv)<=5 else open(sys.argv[5],"rb").read()
md=capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM if mode=="a" else capstone.CS_MODE_THUMB)
for i in md.disasm(src[off:off+n], base+off):
    print("%08x: %-8s %s"%(i.address,i.mnemonic,i.op_str))
