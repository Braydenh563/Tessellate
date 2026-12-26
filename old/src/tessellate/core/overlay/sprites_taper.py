"""Where a desk picture's tail is cut flat, and the fade that hides it (INBOX 1704), split out of sprites.py."""

from __future__ import annotations

from pathlib import Path
from typing import Any

#: Alpha under this is clear: the click-through guard.
ALPHA_FLOOR = 8

#: A picture whose last drawn row is solid this wide was cut there (INBOX 1704: `render_desk_frames.clip_idle_tails` pinned
#: the feminine stand and idle tails to one lowest row, so the tail ends in a flat edge 36 to 45 px wide); its last
#: `TAPER_ROWS` rows fade out instead, so the cut does not read as a straight edge. The drawn box does not move.
CUT_WIDTH, TAPER_ROWS = 12, 6


def cut_row(image: Any) -> int | None:
    """The lowest drawn row of `image` when it ends in a flat cut (`CUT_WIDTH` solid pixels wide), else None."""
    alpha = image.getchannel("A")
    box = alpha.point(lambda a: 255 if a >= ALPHA_FLOOR else 0).getbbox()
    if not box or box[3] < TAPER_ROWS + 2:
        return None
    last = box[3] - 1
    row = alpha.crop((0, last, image.width, last + 1)).point(lambda a: 255 if a >= 200 else 0)
    return last if sum(row.tobytes()) // 255 >= CUT_WIDTH else None


def tapered(image: Any, last: int | None = None) -> Any:
    """`image` with a flat cut at its lowest drawn row faded over `TAPER_ROWS` rows (alpha only); the image itself otherwise.
    `last` is the row to fade up to when the picture is one of a cycle whose other pictures are cut there: a tail that
    swings low enough to be cut in some steps and not in the next would otherwise pop in and out of its fade."""
    from PIL import Image, ImageChops

    if last is None:
        last = cut_row(image)
    if last is None:
        return image
    alpha = image.getchannel("A")
    ramp = Image.new("L", (1, image.height), 255)
    ramp.putdata([255 if y < last - TAPER_ROWS + 1 else round(255 * (last + 1 - y) / (TAPER_ROWS + 1)) if y <= last else 255 for y in range(image.height)])
    image = image.copy()
    image.putalpha(ImageChops.multiply(alpha, ramp.resize(image.size, Image.Resampling.NEAREST)))
    return image


def idle_cut_row(directory: Path) -> int | None:
    """The row the idle cycle is cut at, when any of its pictures is cut there: they all fade from it (see `tapered`)."""
    from PIL import Image

    found = []
    for i in range(24):
        path = directory / f"idle{i}.png"
        if path.is_file():
            with Image.open(path) as im:
                row = cut_row(im.convert("RGBA"))
            if row is not None:
                found.append(row)
    return max(found) if found else None
