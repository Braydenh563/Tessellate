"""Source text: one test reads runner.py, because `_warm_spins` runs on the desktop runner's worker thread with a window, which a test cannot start. L-general-175: the desk companion's draw at 2x scale (owner log: act 91 ms, stand 42 ms, warp 31 ms a tick).

Two lumps found by timing the parts on the shipped art at 192 dpi: the first face on each frame searched the art for the eyes
inside that tick's draw (28 to 49 ms, `faces._match`), and `squashed`/`effect` composited a full canvas to clear faint alpha
(8.5 ms, 3.3 after, feminine stand at 285 by 316)."""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("PIL")

from PIL import Image  # noqa: E402

from tessellate.core.overlay import faces  # noqa: E402
from tessellate.core.overlay import runner  # noqa: E402
from tessellate.core.overlay import sprites as sp  # noqa: E402

FRAMES = Path(__file__).resolve().parent.parent / "frontend" / "img" / "desk"


def test_warm_anchors_finds_every_face_frame_so_a_draw_never_searches(monkeypatch) -> None:
    spr = sp.SpriteSet("masculine", FRAMES)
    monkeypatch.setattr(faces, "_anchors", {})
    assert faces.warm_anchors(spr) == len(faces.FACE_FRAMES)
    assert {name for look, name in faces._anchors if look == "masculine"} == set(faces.FACE_FRAMES)

    def refuse(*a, **k):
        raise AssertionError("a draw searched the art for the eyes")

    monkeypatch.setattr(faces, "_match", refuse)
    for name in faces.FACE_FRAMES:
        faces.eye_anchor(spr, name)


def test_the_runner_hands_the_anchor_search_to_the_worker_with_the_spins() -> None:
    text = Path(runner.__file__).read_text()
    assert "faces.warm_anchors(spr)" in text.split("def _warm_spins", 1)[1].split("def _hand_offs", 1)[0]


@pytest.mark.parametrize("look", ["masculine", "feminine"])
def test_squashed_and_effect_keep_the_halo_guard_without_the_full_canvas_composite(look) -> None:
    spr = sp.SpriteSet(look, FRAMES)
    base = spr.frame("stand", 192)
    for out in (sp.squashed(base, (0.6, 1)), sp.effect(base, None, 0.5), sp.effect(base, ("blink", 0.5, 1), 1.0)):
        image = Image.frombytes("RGBA", (out.width, out.height), out.bgra, "raw", "BGRa")
        assert all(a == 0 or a >= sp.ALPHA_FLOOR for a in image.getchannel("A").tobytes())
    image = Image.frombytes("RGBA", (base.width, base.height), base.bgra, "raw", "BGRa")
    image.putalpha(image.getchannel("A").point(lambda a: a // 3))
    assert sp.cleared_bgra(image) == sp.premultiplied_bgra(sp.clear_faint_alpha(image))
