"""Quantise README shots to an adaptive palette, widest width under the cap.

    python scratchpad/ui-sweeps/shotquant.py [--smooth] docs/screenshots a.png b.png ...

`--smooth` dithers, for a picture with a glow or a sky that bands without it.
"""
import io
import sys
from pathlib import Path

from PIL import Image

CAP = 400 * 1024


def save(im: Image.Image, colours: int, smooth: bool = False) -> bytes:
    # Median cut spends its colours on the large dark ground, and a small accent
    # (a button, a line) came out another hue: the k-means passes pull each
    # colour back to the pixels it stands for.
    q = im.convert("RGB").quantize(colours, method=Image.Quantize.MAXCOVERAGE, kmeans=3, dither=Image.Dither.NONE)
    if smooth:
        q = im.convert("RGB").quantize(palette=q, dither=Image.Dither.FLOYDSTEINBERG)
    buf = io.BytesIO()
    q.save(buf, "PNG", optimize=True)
    return buf.getvalue()


def main(folder: str, names: list[str], smooth: bool = False) -> None:
    for name in names:
        path = Path(folder) / name
        im = Image.open(path)
        width = im.width
        while True:
            src = im if width == im.width else im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
            for colours in (256, 192, 128, 96, 64):
                data = save(src, colours, smooth)
                if len(data) <= CAP:
                    break
            if len(data) <= CAP or width < 900:
                break
            width -= 100
        path.write_bytes(data)
        print(f"{name} {src.width}x{src.height} {len(data) // 1024} KB colours={colours}")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--smooth"]
    main(args[0], args[1:], "--smooth" in sys.argv)
