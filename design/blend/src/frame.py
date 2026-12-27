"""The frame as its own before and after: Library's picture with all but the bars faded. Run from the repo root."""

from pathlib import Path

from PIL import Image

PICS = Path("design/blend/pics")
#: What is chrome in each, in css pixels at 1366: today three stacked bars (203 px) and a foot; the blend a rail, a column of kinds and one line.
CHROME = {"now": [(0, 0, 1366, 203), (0, 734, 1366, 768)], "blend": [(0, 0, 308, 768), (308, 0, 1366, 56)]}

for theme in ("dark", "light"):
    for design, boxes in CHROME.items():
        full = Image.open(PICS / f"lib-{design}-{theme}-1366.webp").convert("RGB")
        scale = full.width / 1366
        ground = full.getpixel((full.width - 40, full.height // 2))
        faded = Image.blend(full, Image.new("RGB", full.size, ground), 0.82)
        for box in boxes:
            box = tuple(round(n * scale) for n in box)
            faded.paste(full.crop(box), box[:2])
        faded.save(PICS / f"frame-{design}-{theme}-1366.webp", quality=88)
