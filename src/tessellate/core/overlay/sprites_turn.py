"""The drawn boxes of a picture turned about a point (L-general-3301), split out of sprites.py."""

from __future__ import annotations

import math
from typing import Any

from tessellate.core.overlay.sprites_taper import ALPHA_FLOOR


def turned_boxes(image: Any, cx: float, cy: float, steps: int) -> list[tuple[int, int, int, int]]:
    """The box `image` is drawn in at each of `steps` equal turns of a full circle about (`cx`, `cy`), clockwise on screen,
    from the outline of the one picture. A thrown figure meets the floor by these, so each is the box of its own angle."""
    alpha = image.getchannel("A").point(lambda a: 255 if a >= ALPHA_FLOOR else 0)
    rows = [(y, alpha.crop((0, y, image.width, y + 1)).getbbox()) for y in range(image.height)]
    outline = [(x - cx, y + down - cy) for y, box in rows if box for x in (box[0], box[2]) for down in (0, 1)]
    boxes = []
    for step in range(steps):
        cos, sin = math.cos(math.tau * step / steps), math.sin(math.tau * step / steps)
        xs, ys = [x * cos - y * sin for x, y in outline], [x * sin + y * cos for x, y in outline]
        boxes.append((math.floor(cx + min(xs)), math.floor(cy + min(ys)), math.ceil(cx + max(xs)), math.ceil(cy + max(ys))))
    return boxes
