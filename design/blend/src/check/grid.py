import sys
from PIL import Image

out, cols, w, *names = sys.argv[1:]
cols = int(cols)
w = int(w)
ims = []
for n in names:
    import os

    if not os.path.exists(n + ".png"):
        print("MISSING", n)
        continue
    i = Image.open(n + ".png").convert("RGB")
    ims.append(i.resize((w, int(i.height * w / i.width))))
h = max(i.height for i in ims) + 6
rows = (len(ims) + cols - 1) // cols
o = Image.new("RGB", (cols * (w + 6), rows * h), (128, 0, 128))
for k, i in enumerate(ims):
    o.paste(i, ((k % cols) * (w + 6), (k // cols) * h))
o.save(out)
