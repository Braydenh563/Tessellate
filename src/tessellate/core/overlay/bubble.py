"""The desk companion's remark bubble: its picture and where it goes (L-chat-1382), for Windows and X11 alike.

Drawn with Pillow into premultiplied BGRA, the form both overlay hosts present; shown in a window of its own that no
click reaches (`Host(through=True)`)."""

from __future__ import annotations

from typing import Any

#: Sizes at 96 dpi.
MAX_WIDTH = 280
FONT_SIZE = 14
PAD_X, PAD_Y, RADIUS, GAP, LINE_GAP = 12, 9, 10, 4, 3
LINES = 2
#: Seconds up: enough to read it, as the in-app bubble's (2.5 s and 60 ms a character, 12 s at most).
SECONDS_BASE, SECONDS_CHAR, SECONDS_MAX = 4.0, 0.06, 12.0
#: Dark words on a light card read on any wallpaper.
CARD, EDGE, INK = (250, 250, 248, 255), (120, 124, 134, 255), (28, 30, 36, 255)
FONTS = ("segoeui.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf", "arial.ttf")


def seconds(text: str) -> float:
    return min(SECONDS_MAX, SECONDS_BASE + SECONDS_CHAR * len(text))


def _font(size: int) -> Any:
    from PIL import ImageFont

    for name in FONTS:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def wrap(text: str, dpi: int) -> list[str]:
    """`text` in at most `LINES` lines of the bubble's width; what does not fit ends the last with an ellipsis."""
    scale = dpi / 96
    font, room = _font(round(FONT_SIZE * scale)), (MAX_WIDTH - 2 * PAD_X) * scale
    words, lines = text.split(), []
    while words and len(lines) < LINES:
        line = words.pop(0)
        while words and font.getlength(f"{line} {words[0]}") <= room:
            line = f"{line} {words.pop(0)}"
        lines.append(line)
    if not lines:
        return []
    last = lines[-1]
    if words or font.getlength(last) > room:
        while last and font.getlength(last + "…") > room:
            last = last[:-1]
        lines[-1] = last.rstrip(" ,.;:") + "…"
    #: One word wider than the bubble on an earlier line is cut the same way.
    for i, line in enumerate(lines[:-1]):
        while font.getlength(line) > room:
            line = line[:-2] + "…"
        lines[i] = line
    return lines


def render(text: str, dpi: int) -> tuple[bytes, int, int]:
    """(premultiplied BGRA, width, height) of the bubble at `dpi`."""
    from PIL import Image, ImageChops, ImageDraw

    scale = dpi / 96
    font = _font(round(FONT_SIZE * scale))
    lines = wrap(text, dpi)
    step = round((FONT_SIZE + LINE_GAP) * scale)
    pad_x, pad_y = round(PAD_X * scale), round(PAD_Y * scale)
    width = round(max(font.getlength(line) for line in lines)) + 2 * pad_x
    height = step * len(lines) + 2 * pad_y
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((0, 0, width - 1, height - 1), round(RADIUS * scale), fill=CARD, outline=EDGE, width=max(1, round(scale)))
    for i, line in enumerate(lines):
        draw.text((pad_x, pad_y + i * step), line, font=font, fill=INK)
    r, g, b, a = image.split()
    r, g, b = (ImageChops.multiply(band, a) for band in (r, g, b))
    return Image.merge("RGBA", (b, g, r, a)).tobytes(), width, height


def place(figure: tuple[int, int, int, int], size: tuple[int, int], work: tuple[int, int, int, int], dpi: int = 96) -> tuple[int, int]:
    """Top-left of the bubble: centred over the figure, under it when there is no room above, kept inside the work
    area (left, top, right, bottom). `figure` is (x, y, width, height) as drawn."""
    fx, fy, fw, fh = figure
    width, height = size
    gap = round(GAP * dpi / 96)
    left, top, right, bottom = work
    x = min(max(fx + (fw - width) // 2, left), right - width)
    y = fy - height - gap
    if y < top:
        y = min(fy + fh + gap, bottom - height)
    return x, max(y, top)
