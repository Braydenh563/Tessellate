"""L-general-801: the desk figure dozed with its eyes four tenths open. `doze` wore `sleepy` (lid 0.6) over the sat
picture for the first fifth of the act (34 s of a 170 s doze, measured), so a third of each iris showed under the lid
while it was meant to be asleep. Asleep is its own look with the lid all the way down; the nap's picture (`sleep`)
has its eyes shut in the art and must stay that way at every size."""

from __future__ import annotations

import pytest
from PIL import Image

from tessellate.core.overlay import faces
from tessellate.core.overlay.sprites import SpriteSet
from tests.test_overlay_parity_1683 import still

LOOKS = ("masculine", "feminine")
DPIS = (96, 120, 144, 192)
#: An iris is the darkest thing on the face: the lash line of a shut eye is lighter and one px thin.
IRIS_LUM, PUPIL_LUM = 40.0, 25.0


def _lum(p: tuple) -> float:
    return 0.299 * p[0] + 0.587 * p[1] + 0.114 * p[2]


def _image(frame) -> Image.Image:
    return Image.frombytes("RGBA", (frame.width, frame.height), frame.bgra, "raw", "BGRa")


def _iris_showing(s: SpriteSet, name: str, dpi: int, face: tuple[str, int] | None) -> int:
    """Iris-dark pixels in the eye box of the picture as drawn (the face layer resamples the head, so the count is of
    what is on screen, not of what was left alone)."""
    base = s.frame(name, dpi, False)
    drawn = _image(faces.draw(s, name, base, False, None, face, base) if face else base)
    cx, cy, k = faces.head_point(s, name, base, False, None)
    half_w, half_h = (faces.EYE_GAP + faces.EYE_RX) * k, faces.EYE_RY * k
    count = 0
    for y in range(int(cy - half_h), int(cy + half_h) + 1):
        for x in range(int(cx - half_w), int(cx + half_w) + 1):
            p = drawn.getpixel((x, y))
            count += p[3] > 200 and _lum(p) < IRIS_LUM
    return count


def _pupil_run(image: Image.Image) -> int:
    """The tallest column of pupil-dark pixels in the head half of a picture: 2 or more is an open eye."""
    best = 0
    for x in range(image.width):
        run = 0
        for y in range(image.height // 2):
            p = image.getpixel((x, y))
            run = run + 1 if p[3] > 200 and _lum(p) < PUPIL_LUM else 0
            best = max(best, run)
    return best


def test_asleep_is_a_look_with_the_lid_all_the_way_down_and_doze_wears_it() -> None:
    assert faces.EXPRESSIONS["asleep"].lid == 1.0
    assert faces.ACT_FACES["doze"] == "asleep"
    assert faces.EXPRESSIONS["sleepy"].lid == 0.6  # the awake half-lid is not what changed


@pytest.mark.parametrize("look", LOOKS)
@pytest.mark.parametrize("dpi", DPIS)
def test_no_iris_shows_on_the_sat_picture_under_the_asleep_look(look: str, dpi: int) -> None:
    s = SpriteSet(look)
    assert _iris_showing(s, "sit", dpi, None) >= 4, "the measure sees an open eye"
    assert _iris_showing(s, "sit", dpi, ("sleepy", 3)) >= 1, "and a half-lid's"
    assert _iris_showing(s, "sit", dpi, ("asleep", 3)) == 0


@pytest.mark.parametrize("look", LOOKS)
@pytest.mark.parametrize("dpi", DPIS)
def test_the_nap_picture_has_no_open_eye(look: str, dpi: int) -> None:
    s = SpriteSet(look)
    assert _pupil_run(_image(s.frame("sit", dpi, False))) >= 2, "the measure sees an open eye"
    assert _pupil_run(_image(s.frame("sleep", dpi, False))) <= 1


@pytest.mark.parametrize("look", LOOKS)
def test_a_whole_doze_shows_no_iris_once_the_lids_are_down(look: str) -> None:
    e, s, t = still(look)
    e._start_act("doze", t)
    start, length = t, e.act_len
    seen: dict[tuple, float] = {}
    easing = 0.0
    while e.state == "act" and e.act == "doze" and t < start + length - 0.05:
        t += 0.05
        out = e.update(t)
        if e.state != "act":
            break
        assert out.frame in ("sit", "sleep"), out.frame
        if out.frame == "sit":
            assert out.face is not None and out.face[0].split("|")[0].split("~")[0] == "asleep", out.face
            if out.face[1] < 3:
                easing += 0.05
                continue
        seen.setdefault((out.frame, out.face if out.frame == "sit" else None), t)
    assert {k[0] for k in seen} == {"sit", "sleep"}, seen
    assert easing <= 1.0, easing  # the lids take under a second to come down and to lift
    for frame, face in seen:
        if frame == "sit":
            assert _iris_showing(s, "sit", 96, face) == 0, face
        else:
            assert _pupil_run(_image(s.frame("sleep", 96, False))) <= 1


@pytest.mark.parametrize("look", LOOKS)
def test_a_nap_is_drawn_from_the_shut_picture_with_no_face_over_it(look: str) -> None:
    e, _s, t = still(look)
    assert e.command("nap", t)
    frames = set()
    for _ in range(1200):
        t += 0.05
        out = e.update(t)
        if e.state == "sleep":
            frames.add((out.frame, out.face))
    assert frames == {("sleep", None)}, frames
