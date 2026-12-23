"""Run a ROM headless in Mesen 2 and capture screenshots / memory at given frames.

usage: mesen_run.py ROM OUTDIR "frame[:key,key...]" ...  [--input "start:end:key,key" ...]
  shots: list of frames to screenshot.
  inputs: hold keys (a,b,start,select,up,down,left,right,l,r) from frame start to end.
  --dump frame:memtype:start:len   dump memory (hex) to OUTDIR/dump_<frame>_<memtype>.bin
"""
import sys, subprocess, os, re, argparse, tempfile, shutil, glob

SAVES = os.path.expanduser("~/Library/Application Support/Mesen2/Saves")
MESEN = os.environ.get("MESEN", "/Applications/Mesen.app/Contents/MacOS/Mesen")

def run(rom, outdir, shots, inputs=(), dumps=(), timeout=900, maxframe=None, savestate_frame=None, evals=(), writes=(), extra_lua=(), sav=None):
    os.makedirs(outdir, exist_ok=True)
    maxf = maxframe or max([s for s in shots] + [int(d.split(":")[0]) for d in dumps] + [int(e.split(":")[0]) for e in evals] + [1]) + 1
    lua = ["local f=0", "local shots={%s}" % ",".join("[%d]=true" % s for s in shots),
           "local inputs={%s}" % ",".join('{%d,%d,{%s}}' % (a, b, ",".join('%s=true' % k for k in keys.split(","))) for a, b, keys in inputs),
           "local dumps={%s}" % ",".join('{%s,emu.memType.%s,%s,%s}' % tuple(d.split(":")) for d in dumps),
           "local evals={%s}" % ",".join('{%s,function() return %s end}' % (e.split(":",1)[0], e.split(":",1)[1]) for e in evals),
           "local writes={%s}" % ",".join('{%s,%s,emu.memType.%s,%s,%s}' % tuple(w.split(":")) for w in writes),
           """
local function hex(s) return (s:gsub(".", function(c) return string.format("%02x", string.byte(c)) end)) end
emu.addEventCallback(function()
  local inp = {}
  for _,v in ipairs(inputs) do
    if f >= v[1] and f < v[2] then for k,_ in pairs(v[3]) do inp[k]=true end end
  end
  emu.setInput(inp, 0)
end, emu.eventType.inputPolled)
emu.addEventCallback(function()
  f = f + 1
  if shots[f] then print("SHOT:"..f..":"..hex(emu.takeScreenshot())) end
  for i,d in ipairs(dumps) do
    if d[1] == f then
      local t = {}
      for a = d[3], d[3]+d[4]-1 do t[#t+1] = string.format("%02x", emu.read(a, d[2])) end
      print("DUMP:"..f..":"..d[3]..":"..i..":"..table.concat(t))
    end
  end
  for _,e in ipairs(evals) do if e[1] == f then print("EVAL:"..f..":"..tostring(e[2]())) end end
  for _,w in ipairs(writes) do if f >= w[1] and f <= w[2] then emu.write(w[4], w[5], w[3]) end end
  if f >= MAXF then emu.stop(0) end
end, emu.eventType.endFrame)
""".replace("MAXF", str(maxf))] + [open(x).read() for x in extra_lua]
    with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as fh:
        fh.write("\n".join(lua)); script = fh.name
    # run a uniquely named copy so Mesen starts with no save file (it keeps
    # battery/EEPROM saves per ROM name between runs), then remove that save
    tmpdir = tempfile.mkdtemp()
    name = "mesenrun_%d" % os.getpid()
    tmprom = os.path.join(tmpdir, name + os.path.splitext(rom)[1])
    shutil.copyfile(rom, tmprom)
    if sav:  # start from this save file (EEPROM contents)
        shutil.copyfile(sav, os.path.join(SAVES, name + ".sav"))
    try:
        p = subprocess.run([MESEN, "--testrunner", "--timeout=%d" % timeout, "--noaudio", "--emulation.emulationSpeed=0", "--nes.fdsAutoInsertDisk=true", "--nes.fdsFastForwardOnLoad=true", tmprom, script], capture_output=True, text=True, timeout=timeout + 30)
    finally:
        os.unlink(script)
        shutil.rmtree(tmpdir, ignore_errors=True)
        for sav in glob.glob(os.path.join(SAVES, name + ".*")):
            os.unlink(sav)
    out = []
    for line in p.stdout.splitlines():
        if line.startswith("SHOT:"):
            _, fr, h = line.split(":", 2)
            path = os.path.join(outdir, "shot_%05d.png" % int(fr))
            open(path, "wb").write(bytes.fromhex(h)); out.append(path)
        elif line.startswith("DUMP:"):
            _, fr, start, i, h = line.split(":", 4)
            mt = dumps[int(i) - 1].split(":")[1]
            path = os.path.join(outdir, "dump_%05d_%s_%x.bin" % (int(fr), mt, int(start)))
            open(path, "wb").write(bytes.fromhex(h)); out.append(path)
        elif line.strip():
            print(line if line.startswith("EVAL:") else line[:300])
    return out

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("rom"); ap.add_argument("outdir")
    ap.add_argument("--shots", default="")
    ap.add_argument("--input", action="append", default=[])
    ap.add_argument("--dump", action="append", default=[])
    ap.add_argument("--frames", type=int)
    ap.add_argument("--sav", help="save file to start from (default: none)")
    ap.add_argument("--lua", action="append", default=[], help="extra Lua file appended to the script (sees frame counter f)")
    ap.add_argument("--eval", action="append", default=[], help="frame:lua_expr")
    ap.add_argument("--write", action="append", default=[], help="from:to:memtype:addr:value")
    a = ap.parse_args()
    shots = [int(x) for x in a.shots.split(",") if x]
    inputs = [(int(s.split(":")[0]), int(s.split(":")[1]), s.split(":")[2]) for s in a.input]
    for p in run(a.rom, a.outdir, shots, inputs, a.dump, maxframe=a.frames, evals=a.eval, writes=a.write, extra_lua=a.lua, sav=a.sav):
        print(p)
