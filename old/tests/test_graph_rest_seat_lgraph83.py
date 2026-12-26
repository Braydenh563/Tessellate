"""Source text: the rest layer's bands need a browser to paint; s83.js measures them, this pins the reuse.

L-graph-83: the hover warm paints the rest layer in eight bands, and each band's `gcDraw` seated every
name again (18 to 41 ms a band at 4x CPU on 2,000 notes). The bands of one build share one picture, so
the seating is made once and kept by what it was made from (`gcSeatSig`).
"""

from pathlib import Path

MORE = (Path(__file__).resolve().parent.parent / "frontend/js/graph-canvas-frame-more.js").read_text(encoding="utf-8")


def _body(name: str) -> str:
    body = MORE[MORE.index(f"function {name}(") :]
    return body[: body.index("\n  function ")]


def test_a_rest_band_reuses_a_seating_made_from_the_same_inputs() -> None:
    """The reuse is keyed by the seating's inputs, so a band of a changed picture seats again."""
    rest = _body("gcSeatRest")
    assert 's.paintMode !== "rest"' in rest
    assert "gcSeatSig(job)" in rest
    assert "kept.sig === sig" in rest and "kept.nodes === s.nodes" in rest


def test_the_seating_asks_for_the_rest_reuse_before_seating_in_the_frame() -> None:
    """A band that finds a kept seating must not build label items or place them."""
    seat = _body("gcSeatLabels")
    assert seat.index("gcSeatRest(job)") < seat.index("gcSeatStep(job, job.slice.pause)")


def test_a_rest_seating_is_kept_with_its_signature_and_counts() -> None:
    """The kept entry carries what the debug surface and the fit read (wanted, priority)."""
    rest = _body("gcSeatRest")
    assert "s.seatRest = " in rest
    for part in ("placed", "wanted", "priority"):
        assert part in rest, part
