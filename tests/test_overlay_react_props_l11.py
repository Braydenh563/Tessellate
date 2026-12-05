"""L-ui-modernisation-11: the desk's note and search reactions wear what the app's do. A long note puts reading glasses on the
eyes, a private one puts the hands over them, a remark opens a bubble over the head. Measured on the shipped `stand` frame
at 96 px: where the drawn pixels fall against the figure's box (the eyes sit about 0.33 of its height down)."""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("PIL")

from tessellate.core.overlay import behaviour as bh  # noqa: E402
from tessellate.core.overlay import extras, faces, props  # noqa: E402
from tessellate.core.overlay.sprites import SpriteSet  # noqa: E402

EYE_SHARE = 0.33


def _changed(look: str, name: str, phase: int = 0, flip: bool = False) -> tuple[np.ndarray, tuple, int]:
    base = SpriteSet(look).frame("stand", 96, False)
    drawn = props.draw(base, (name, phase, 3), flip)
    m = (drawn.width - base.width) // 2
    a = np.frombuffer(base.bgra, np.uint8).reshape(base.height, base.width, 4)
    b = np.frombuffer(drawn.bgra, np.uint8).reshape(drawn.height, drawn.width, 4)
    pad = np.zeros_like(b)
    pad[m : m + base.height, m : m + base.width] = a
    diff = np.abs(pad.astype(int) - b.astype(int)).max(axis=2) > 40  # what the prop drew, not the resampling's faint noise
    return diff, drawn.box, m


@pytest.mark.parametrize("look", ("masculine", "feminine"))
@pytest.mark.parametrize("name", ("glasses", "hands"))
def test_glasses_and_hands_sit_on_the_eyes(look: str, name: str) -> None:
    diff, box, _ = _changed(look, name)
    ys, xs = np.nonzero(diff)
    assert len(ys), name
    top, bottom = box[1], box[3]
    mid = (ys.min() + ys.max()) / 2
    assert abs((mid - top) / (bottom - top) - EYE_SHARE) < 0.06, (name, (mid - top) / (bottom - top))
    centre = (box[0] + box[2]) / 2
    assert abs((xs.min() + xs.max()) / 2 - centre) < 0.12 * (box[2] - box[0]), name


@pytest.mark.parametrize("look", ("masculine", "feminine"))
def test_the_bubble_is_over_the_head(look: str) -> None:
    diff, box, _ = _changed(look, "bubble")
    ys, _ = np.nonzero(diff)
    assert ys.max() < box[1] + 0.12 * (box[3] - box[1]), "nothing of it falls below the top of the head"
    assert ys.min() >= 0


@pytest.mark.parametrize("name,steps", (("glasses", 2), ("hands", 2), ("bubble", 3)))
def test_each_moves_and_turns_with_the_figure(name: str, steps: int) -> None:
    base = SpriteSet("masculine").frame("stand", 96, False)
    pics = [props.draw(base, (name, k, 3), False).bgra for k in range(steps)]
    assert len(set(pics)) == steps and all(p != base.bgra for p in pics)
    assert props.draw(base, (name, 0, 1), False).bgra != pics[0], "fetched in steps"


def test_the_reactions_play_the_acts_that_carry_them() -> None:
    extras.register()
    for kind, act, prop in (("long_note", "read_closely", "glasses"), ("private_note", "cover_eyes", "hands"), ("remark", "remark_say", "bubble")):
        assert extras.REACTIONS[kind].act == act
        assert props.spec_of(act).prop == prop
        assert act in bh.ACTIVITIES and bh.ACTIVITIES[act].where == "react" and act in faces.ACT_FACES
        view = props.view(act, 0.5, 1.0, 3.0)
        assert view is not None and view[0] == prop and view[2] == 3
        assert props.view(act, 0.0, 0.0, 3.0) is None, "put away at the ends"
    assert "peek_back" in extras.REACT_ACTS and extras.REACTIONS["fullscreen_app"].act == "peek_back"
