"""Tile $SCRATCH/sheet/NN-act.png into numbered sheets (number only, never the act's name) plus a key.txt kept apart.
    .venv/bin/python scratchpad/ui-sweeps/actsheet.py /tmp/mm-c3/sheet [per_sheet=24]"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

d = Path(sys.argv[1])
per = int(sys.argv[2]) if len(sys.argv) > 2 else 24
files = sorted(d.glob("[0-9][0-9]-*.png"))
(d / "key.txt").write_text("\n".join(f"{f.name[:2]} {f.stem[3:]}" for f in files) + "\n")
cols, cw, ch = 6, 190, 220
for s in range(0, len(files), per):
    chunk = files[s : s + per]
    rows = (len(chunk) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cw, rows * ch), "white")
    dr = ImageDraw.Draw(sheet)
    for i, f in enumerate(chunk):
        im = Image.open(f).convert("RGB")
        im.thumbnail((cw - 8, ch - 28))
        x, y = (i % cols) * cw, (i // cols) * ch
        sheet.paste(im, (x + 4, y + 24))
        dr.text((x + 6, y + 6), f.name[:2], fill="black")
        dr.rectangle((x, y, x + cw - 1, y + ch - 1), outline="#ccc")
    sheet.save(d / f"sheet-{s // per + 1}.png")
