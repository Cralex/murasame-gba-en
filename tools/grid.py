import sys, glob
from PIL import Image, ImageDraw
fs = sorted(glob.glob(sys.argv[1] + "/shot_*.png")); cols = int(sys.argv[3]) if len(sys.argv) > 3 else 4
ims = [Image.open(f) for f in fs]; w, h = ims[0].size
W = Image.new("RGB", (w * cols, (h + 12) * ((len(ims) + cols - 1) // cols)), (50, 50, 50)); d = ImageDraw.Draw(W)
for i, (f, im) in enumerate(zip(fs, ims)):
    x, y = (i % cols) * w, (i // cols) * (h + 12)
    W.paste(im, (x, y + 12)); d.text((x + 2, y), f.split("_")[-1][:-4], fill=(255, 255, 0))
W.save(sys.argv[2])
