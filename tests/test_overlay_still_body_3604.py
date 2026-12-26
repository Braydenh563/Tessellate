"""L-general-3604: the desktop companion's picture was about 100 strip transforms a tick, though no strand moves the head and
the torso's middle, and a strand's rows above the waist all move alike. The still columns are now warped once per picture and
pose, the rows above the waist are one quad a column, and a prop composites only the rectangle it draws in."""

from __future__ import annotations

import numpy as np
import pytest
from PIL import Image

from tessellate.core.overlay import behaviour as bh, props, sprites

LEAN = (1.0, 1.0, -0.04, 0.0)


def pixels(frame: sprites.Frame) -> np.ndarray:
    return np.frombuffer(frame.bgra, np.uint8).reshape(frame.height, frame.width, 4).astype(int)


@pytest.fixture
def transforms(monkeypatch):
    """Every Pillow transform a warp asks for: (method, how many quads)."""
    seen: list[tuple[int, int]] = []
    real = Image.Image.transform

    def spy(self, size, method, data=None, *args, **kwargs):
        seen.append((int(method), len(data) if method == Image.Transform.MESH else 1))
        return real(self, size, method, data, *args, **kwargs)

    monkeypatch.setattr(Image.Image, "transform", spy)
    return seen


@pytest.mark.parametrize("look", ["masculine", "feminine"])
def test_a_flowing_tick_warps_only_what_the_strands_move(look, transforms):
    s, flow = sprites.SpriteSet(look), bh.Flow()
    s.posed("stand", 192, False, LEAN, flow.view(10.0))
    transforms.clear()
    s.posed("stand", 192, False, LEAN, flow.view(10.5))
    assert [m for m, _n in transforms] == [Image.Transform.MESH], "the leaned head and torso are the last tick's"
    lower = sprites.POSE_STRIPS // 2 * bh.FLOW_BANDS
    assert transforms[0][1] < lower, transforms  # 60 or so; about 100 before


def test_a_lean_is_a_slope_with_no_steps():
    """A plain post down the picture, still water: a strip per 13 rows moved it half a px at a time (0.46 at this lean)."""
    s = sprites.SpriteSet("masculine")
    w, h = s.size(192)
    post = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    post.paste((90, 120, 200, 255), (w // 2 - 20, 10, w // 2 + 20, h - 10))
    base = sprites.Frame(w, h, sprites.premultiplied_bgra(post), box=(20, 10, w - 20, h - 10))
    leaned = pixels(s._flowed(base, post, *LEAN, (0,) * (bh.FLOW_BANDS * sprites.FLOW_FIELDS)))[20:h - 20, :, 3].astype(float)
    middle = (leaned * np.arange(w)).sum(1) / leaned.sum(1)
    step = np.diff(middle)
    assert abs(step.mean() + LEAN[2] * 0.9) < 0.002, step.mean()
    assert np.abs(step - step.mean()).max() < 0.1, np.abs(step - step.mean()).max()


def test_the_kept_body_is_the_pictures_own():
    """Two pictures under one pose, drawn in turn, never show each other's head."""
    s, view = sprites.SpriteSet("masculine"), bh.Flow().view(5.0)
    fresh = {n: sprites.SpriteSet("masculine").posed(n, 192, False, LEAN, view).bgra for n in ("stand", "sit")}
    for name in ("stand", "sit", "stand", "sit"):
        s._posed.clear()
        assert s.posed(name, 192, False, LEAN, view).bgra == fresh[name]
    assert len(s._leaned_kept) <= sprites.LEANED_KEEP


@pytest.mark.parametrize("name", ["book", "beanbag"])
def test_a_prop_leaves_the_picture_outside_it_alone(name):
    frame = sprites.SpriteSet("masculine").frame("stand", 192, False)
    drawn = props.draw(frame, (name, 0, 3), False)
    m = drawn.pad_x - frame.pad_x
    was, now = pixels(frame), pixels(drawn)[m:m + frame.height, m:m + frame.width]
    changed = np.argwhere((was != now).any(2))
    layer = next(reversed(props._LAYERS.values()))
    x0, y0, x1, y1 = layer.getbbox()
    assert len(changed) and drawn.bgra != frame.bgra
    assert changed[:, 1].min() + m >= x0 and changed[:, 1].max() + m < x1
    assert changed[:, 0].min() + m >= y0 and changed[:, 0].max() + m < y1
