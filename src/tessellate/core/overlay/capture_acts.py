"""The desk acts' pictures for a companion made from the person's own figure (L-chat-916).

Atlas has five pictures the app drew first (`sprites.EXTRA_FRAMES`: `dangle`, `kick0`, `kick1`, `hang_one`,
`meditate`); a figure captured from the app window has only what `capture.CAPTURED` names, so those acts drew the sit
and the hang. They are made here from the captured frames, the way `capture.draw_card` makes the card frames, with
Pillow and no new art: the legs of the sit let down and swung, the hang swung about one held hand, the sit with the
blink's shut eyes. Each is on the capture's own canvas, so `capture.write_set` crops them with the rest, and each
keeps the sit's (or the hang's) place: the seat and the held hand stay where the engine plants them.

A figure the pictures cannot be read from (no eyes that blink, no gap between legs) gets none of that picture: the
acts draw their `sprites.EXTRA_FALLBACK`, as before.
"""

from __future__ import annotations

from typing import Any

from tessellate.core.overlay import sprites

#: The legs are let down this many times their sit length, and swung by this much sideways per row of their length.
DANGLE_STRETCH = 1.9
KICK_SHEAR = 0.45
#: Used when no gap between the legs is found: the bottom share of the sit's height taken for legs.
LEG_SHARE = 0.15
#: The hang swung about the held hand (degrees, counter-clockwise: the let-go side drops).
HANG_TILT = 7.0
#: How far the sit's head may sit from the stand's when the shut eyes are matched into it, in 2x pixels.
EYE_REACH = 12


def _drawn(im: Any) -> tuple[int, int, int, int] | None:
    return im.getchannel("A").point(lambda a: 255 if a >= sprites.ALPHA_FLOOR else 0).getbbox()


def _runs(row: bytes) -> int:
    """How many separate drawn runs a row of alpha values holds."""
    runs, inside = 0, False
    for a in row:
        if a >= sprites.ALPHA_FLOOR and not inside:
            runs += 1
        inside = a >= sprites.ALPHA_FLOOR
    return runs


def leg_row(sit: Any) -> int | None:
    """The first row of the legs in `sit`: going up from the feet, the last row that still shows two legs with a gap
    between them (a share of the height when there is none), None for a frame with nothing drawn."""
    box = _drawn(sit)
    if box is None:
        return None
    left, top, right, bottom = box
    alpha = sit.getchannel("A").crop((left, top, right, bottom))
    w, h = alpha.size
    data = alpha.tobytes()
    row = h - 1
    while row >= 0 and _runs(data[row * w:(row + 1) * w]) < 2:
        row -= 1
    if row < 0:  # no gap anywhere: the legs are a share of the height
        return top + round(h * (1 - LEG_SHARE))
    while row > 0 and _runs(data[(row - 1) * w:row * w]) >= 2:
        row -= 1
    return top + row


def _legs_let_down(sit: Any, split: int, shear: float) -> Any:
    """`sit` with the rows from `split` down stretched `DANGLE_STRETCH` times, then swung sideways by `shear`."""
    from PIL import Image

    w, h = sit.size
    legs = sit.crop((0, split, w, h))
    long = max(1, round(legs.height * DANGLE_STRETCH))
    legs = legs.resize((w, long), Image.Resampling.BICUBIC)
    if shear:
        legs = legs.transform((w, long), Image.Transform.AFFINE, (1, -shear, 0, 0, 1, 0), Image.Resampling.BICUBIC)
    out = sit.copy()
    out.paste((0, 0, 0, 0), (0, split, w, h))
    out.alpha_composite(legs.crop((0, 0, w, min(long, h - split))), (0, split))
    return out


def _held_hand(hang: Any) -> tuple[int, int] | None:
    """The top of the right hand in `hang`: the topmost drawn pixel in its right half."""
    box = _drawn(hang)
    if box is None:
        return None
    half = (box[0] + box[2]) // 2
    right = hang.getchannel("A").point(lambda a: 255 if a >= sprites.ALPHA_FLOOR else 0).crop((half, 0, hang.width, hang.height))
    top = right.getbbox()
    if top is None:
        return None
    row = right.crop((0, top[1], right.width, top[1] + 1)).getbbox()
    return half + (row[0] + row[2]) // 2, top[1]


def _shut_eyes(stand: Any, blink: Any, sit: Any) -> Any | None:
    """`sit` with the eyes of `blink`: the patch where `blink` differs from `stand`, pasted where the stand's eye
    region best matches the sit (its head is a few px off); None when the blink changes nothing."""
    from PIL import ImageChops, ImageStat

    diff = ImageChops.difference(stand.convert("RGB"), blink.convert("RGB")).convert("L").point(lambda v: 255 if v > 24 else 0)
    box = diff.getbbox()
    if box is None:
        return None
    pad = 3
    box = (max(0, box[0] - pad), max(0, box[1] - pad), min(sit.width, box[2] + pad), min(sit.height, box[3] + pad))
    ref, best = stand.crop(box), None
    for dy in range(-EYE_REACH, EYE_REACH + 1):
        for dx in range(-EYE_REACH, EYE_REACH + 1):
            here = sit.crop((box[0] + dx, box[1] + dy, box[2] + dx, box[3] + dy))
            err = sum(ImageStat.Stat(ImageChops.difference(ref, here)).mean)
            if best is None or err < best[0]:
                best = (err, dx, dy)
    assert best is not None
    out = sit.copy()
    out.paste(blink.crop(box), (box[0] + best[1], box[1] + best[2]))
    return out


def derive(frames: dict[str, Any]) -> dict[str, Any]:
    """The pictures `sprites.EXTRA_FRAMES` lists that can be made from the captured `frames` (name to RGBA image, all
    one size), name to image; a picture the figure does not allow is left out."""
    made: dict[str, Any] = {}
    sit, hang = frames["sit"], frames["hang"]
    split = leg_row(sit)
    if split is not None:
        made["dangle"] = _legs_let_down(sit, split, 0.0)
        made["kick0"] = _legs_let_down(sit, split, KICK_SHEAR)
        made["kick1"] = _legs_let_down(sit, split, -KICK_SHEAR)
    held = _held_hand(hang)
    if held is not None:
        from PIL import Image

        made["hang_one"] = hang.rotate(HANG_TILT, Image.Resampling.BICUBIC, center=held)
    shut = _shut_eyes(frames["stand"], frames["blink"], sit)
    if shut is not None:
        made["meditate"] = shut
    return made
