"""Source text: the behaviour needs a laid-out browser; measured there, the source is pinned here.

L-whiteboard-1905: a sketch grip's hit reach goes outward only."""
import re
from pathlib import Path

CSS = (Path(__file__).resolve().parent.parent / "frontend/css/library-lazy.css").read_text()


def test_every_grip_clips_its_inner_sides():
    for handle in ("nw", "n", "ne", "e", "se", "s", "sw", "w"):
        assert re.search(
            r'\.wb-sketch-resize-handle\[data-handle="%s"\]\s*\{\s*clip-path: inset\(' % handle, CSS
        ), handle


def test_inner_reach_matches_the_stroke_half():
    assert "--wb-grip-in: 7px" in CSS and "--wb-grip-in: 17px" in CSS
