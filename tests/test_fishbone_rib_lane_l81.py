"""L-general-81: a fishbone rib on a tall map drops down a lane off the head, not one long diagonal.

Why a source test: the geometry only shows in the browser (maplayouts sweep, 200 topics),
so this pins the branch that sweep needs so it cannot be dropped unseen.

Reads source text because: the lane geometry shows only in a browser sweep, and this pins its branch.
"""

from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "frontend/js/whiteboard-map-edges.js"


def test_collapsed_slant_uses_a_lane_clear_of_the_cause_columns():
    src = SRC.read_text(encoding="utf-8")
    body = src[src.index("function wbMapEdgePathD"):]
    body = body[: body.index("if (style === \"straight\")")]
    assert "foot === a.x1" in body
    assert "const lane" in body and "const kink" in body
