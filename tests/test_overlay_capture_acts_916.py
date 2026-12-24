"""L-chat-916: a companion made from the person's own figure has the pictures of the desk acts that Atlas has
(dangle, the two kicks, the one-handed hang, meditate), derived from its captured frames when the set is written
(`capture_acts`), so the acts no longer fall back to the sit and the hang. Synthetic figures; real Windows unverified."""
from __future__ import annotations

import pytest
from PIL import Image, ImageChops, ImageDraw

from tessellate.core.overlay import capture, sprites

CANVAS = (560, 600)
DERIVED = ("dangle", "kick0", "kick1", "hang_one", "meditate")
SKIN, INK = (170, 110, 70, 255), (30, 20, 40, 255)


def figure(pose: str, eyes: str = "open") -> Image.Image:
    """A head, a body and two legs (a sit sits 3 px lower and 2 px aside); a hang has both arms up to the edge."""
    im = Image.new("RGBA", CANVAS, (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    dx, dy = (2, 3) if pose == "sit" else (0, 0)
    top = 150 if pose == "hang" else 120
    d.ellipse((230 + dx, top + dy, 330 + dx, top + 100 + dy), fill=SKIN)
    d.rectangle((240 + dx, top + 95 + dy, 320 + dx, top + 150 + dy), fill=(230, 110, 100, 255))
    for x in (248, 292):
        d.rectangle((x + dx, top + 150 + dy, x + 22 + dx, top + 185 + dy), fill=SKIN)
    for ex in (258, 300):
        if eyes == "open":
            d.ellipse((ex + dx, top + 40 + dy, ex + 14 + dx, top + 56 + dy), fill=INK)
        else:
            d.line((ex + dx, top + 50 + dy, ex + 14 + dx, top + 50 + dy), fill=INK, width=2)
    if pose == "hang":
        d.rectangle((214, top - 40, 228, top + 90), fill=SKIN)
        d.rectangle((332, top - 40, 346, top + 90), fill=SKIN)
    return im


def captured() -> dict[str, Image.Image]:
    frames = {n: figure("stand") for n in capture.CAPTURED}
    frames["blink"] = figure("stand", "shut")
    frames["sit"] = figure("sit")
    frames["sleep"] = figure("sit", "shut")
    frames["hang"] = figure("hang")
    return frames


def differs(a: Image.Image, b: Image.Image) -> bool:
    return ImageChops.difference(a.convert("RGBA"), b.convert("RGBA")).getbbox(alpha_only=False) is not None


@pytest.fixture()
def made(tmp_path):
    folder = capture.write_set(capture.key_for("fig916"), captured(), root=tmp_path)
    return sprites.SpriteSet(folder.name, tmp_path), folder


def test_a_captured_set_has_the_five_acts_pictures_and_the_engine_sees_them(made) -> None:
    s, folder = made
    assert s.extras() >= frozenset(DERIVED) and s.missing() == []
    sizes = {Image.open(folder / f"{n}.png").size for n in (*capture.CAPTURED, *DERIVED)}
    assert len(sizes) == 1


def test_each_picture_differs_from_the_pose_it_used_to_fall_back_to(made) -> None:
    _s, folder = made
    for name in DERIVED:
        base = Image.open(folder / f"{sprites.EXTRA_FALLBACK[name]}.png")
        moved = differs(Image.open(folder / f"{name}.png"), base)
        assert moved, name


def test_the_seat_line_stays_the_sits_and_the_hem_hangs_under_it(made) -> None:
    s, folder = made
    box = s.metrics(96)
    sit = box[("sit", False)]
    for name in ("dangle", "kick0", "kick1"):
        b = box[(name, False)]
        assert b[3] - sit[3] >= 3, (name, b, sit)  # the hem is let down under the seat
        assert abs(b[1] - sit[1]) <= 1, (name, b, sit)  # the head is where the sit's is
        # nothing above the hip moves: the seat is the sit's line, within 1 logical px
        above = (0, 0, Image.open(folder / "sit.png").size[0], 140)
        seat_moved = differs(Image.open(folder / f"{name}.png").crop(above), Image.open(folder / "sit.png").crop(above))
        assert not seat_moved, name
    m = box[("meditate", False)]
    assert abs(m[3] - sit[3]) <= 1 and abs(m[1] - sit[1]) <= 1


def test_meditate_is_the_sit_with_the_eyes_shut_and_nothing_else_changed(made) -> None:
    _s, folder = made
    sit, med = Image.open(folder / "sit.png").convert("RGBA"), Image.open(folder / "meditate.png").convert("RGBA")
    changed = ImageChops.difference(sit, med).getbbox(alpha_only=False)
    assert changed is not None
    w, h = sit.size
    assert changed[1] > h * 0.2 and changed[3] < h * 0.55  # only the eyes' band


def test_the_one_handed_hang_keeps_the_held_hand_on_the_edge(made) -> None:
    _s, folder = made

    def hand_top(name: str) -> int:
        a = Image.open(folder / f"{name}.png").convert("RGBA").getchannel("A").point(lambda v: 255 if v >= 128 else 0)
        w = a.size[0]
        return min(y for x0 in range(0, w, 12) if (y := (a.crop((x0, 0, min(w, x0 + 12), a.size[1])).getbbox() or (0, 10**6))[1]) < 10**6)

    assert abs(hand_top("hang_one") - hand_top("hang")) <= 2


def test_a_figure_the_derivation_cannot_read_still_gets_its_set(tmp_path) -> None:
    frames = {n: Image.new("RGBA", CANVAS, (0, 0, 0, 0)) for n in capture.CAPTURED}
    for im in frames.values():
        ImageDraw.Draw(im).rectangle((250, 150, 300, 300), fill=SKIN)  # no eyes, no legs: nothing to read
    folder = capture.write_set(capture.key_for("plain"), frames, root=tmp_path)
    assert capture.complete(folder.name, root=tmp_path)
