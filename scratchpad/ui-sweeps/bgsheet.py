"""Lay the pictures of bgsheet.js side by side: one sheet a kind, theme and width; with a second folder, now over proposed.

python bgsheet.py OUT now [proposed] [--only=id,id]
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

given = [a for a in sys.argv[1:] if not a.startswith("--")]
only = {i for a in sys.argv[1:] if a.startswith("--only=") for i in a[7:].split(",")}
out, folders = Path(given[0]), [Path(f) for f in given[1:]]
out.mkdir(parents=True, exist_ok=True)
font = ImageFont.load_default(size=30)
groups: dict[tuple[str, ...], list[str]] = {}
for shot in sorted({p.name for f in folders for p in f.glob("*.jpg")}):
    kind, name, theme, width = shot[:-4].split("-")
    if not only or name in only:
        groups.setdefault((kind, theme, width), []).append(name)
for (kind, theme, width), names in groups.items():
    wide = 400 if int(width) < 600 else 960  # twice the size, to be looked into
    columns = min(len(names), 8 if int(width) < 600 else 4 if len(folders) == 1 else 3)
    ratio = next(Image.open(p).size for f in folders for p in f.glob(f"{kind}-*-{theme}-{width}.jpg"))
    high = round(wide * ratio[1] / ratio[0])
    cell = (high + 40) * len(folders) + 8
    sheet = Image.new("RGB", (columns * (wide + 8), -(-len(names) // columns) * cell), "#777")
    pen = ImageDraw.Draw(sheet)
    for i, name in enumerate(names):
        x, y = i % columns * (wide + 8) + 4, i // columns * cell + 4
        for folder in folders:
            shot = folder / f"{kind}-{name}-{theme}-{width}.jpg"
            pen.text((x, y), f"{name} {folder.name if len(folders) > 1 else ''}", fill="white", font=font)
            if shot.exists():
                sheet.paste(Image.open(shot).convert("RGB").resize((wide, high), Image.LANCZOS), (x, y + 36))
            y += high + 40
    sheet.save(out / f"{kind}-{theme}-{width}.jpg", quality=88)
    print(out / f"{kind}-{theme}-{width}.jpg")
