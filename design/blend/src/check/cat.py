import sys
from PIL import Image

d = __import__("os").environ["SCRATCH"] + "/shots/"
out, vert, *n = sys.argv[1:]
a = [Image.open(d + x + ".png").convert("RGB") for x in n]
if vert == "v":
    o = Image.new("RGB", (max(i.width for i in a), sum(i.height + 8 for i in a)), "red")
    y = 0
    for i in a:
        o.paste(i, (0, y))
        y += i.height + 8
else:
    o = Image.new("RGB", (sum(i.width + 12 for i in a), max(i.height for i in a)), "red")
    x = 0
    for i in a:
        o.paste(i, (x, 0))
        x += i.width + 12
o.save(d + out + ".png")
