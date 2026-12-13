"""Owner 2026-12-05: the Atlas mood change at wake was one 50 to 77 ms task at 4x CPU (traced 85 to 162 ms).

Measured (CDP 4x throttle, `atlasWake(600)` from sleepy, six runs): every run had a long task, 50 to 77 ms; its
hand-over reads (`getComputedStyle`, `getAnimations`) took 0 to 3 ms, so the cost was the one restyle of the
figure's 25 layers (541 elements) after `apply` wrote the mood on all of them. `apply` now writes it in slices of
about 150 elements a frame apart; eight runs after: no task over 50 ms.
"""

from __future__ import annotations

from tests._app_js import JS_DIR

SOURCE = (JS_DIR / "atlas.js").read_text(encoding="utf-8")


def _apply_body() -> str:
    start = SOURCE.index("  const apply = () => {")
    return SOURCE[start : SOURCE.index("  //: **A mood's move hands back, never snaps**", start)]


def test_the_mood_is_written_in_slices_not_on_every_layer_at_once() -> None:
    body = _apply_body()
    assert "weight + size > 150" in body  # a slice is about 150 elements (one frame's restyle, 20 ms at 4x)
    assert "afterFrames(() => run(at + 1), 1)" in body  # the next slice a frame on
    assert "seq !== setAtlasMood.seq" in body  # a newer mood's apply covers every mark: an older chain stops
    assert "document.hidden ? 0" in body  # a hidden tab has no frames: it goes whole


def test_the_ease_class_comes_off_after_the_last_slice() -> None:
    body = _apply_body()
    assert body.index("else if (easeMs)") > body.index("afterFrames"), "the timer starts at the last slice"
