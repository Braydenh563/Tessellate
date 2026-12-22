"""Source text: the scene wiring and the name cut sit inside a canvas frame no node test can run; the
placement itself is run in node below.

L-general-170 led a landmark with nothing free beside its dot out into the open on a grey leader line.
The owner, 2026-12-22 ("my graph looks really busy again"): ten such leaders on 42 notes read as links
and were the largest part of the noise. So the intent of this file moved: the leaders are gone, and a
name that has no place by its own dot is left off until the zoom, the hover or the search gives it one.
"""
import json
from pathlib import Path

from tests.test_graph_label_clarity import CANVAS, PLACE, _box, _function, _run

ROOT_JS = Path(__file__).resolve().parent.parent / "frontend" / "js"
# Under, above, right and left of the dot at (0, 0) taken, and the ring with them.
NEAR = [{"left": -60, "right": 60, "top": -24, "bottom": 24}]


def _place(item: dict, discs: list) -> list:
    call = f"gcPlaceLabels({json.dumps([item])}, {json.dumps(discs)}, null, {json.dumps(NEAR)}, null, Infinity)"
    return _run(PLACE + f"console.log(JSON.stringify({call}))")


def test_a_landmark_with_nothing_free_near_its_dot_is_left_off_never_led_out() -> None:
    hub = _box(1, 0, 15, alts=[(0, -15), (30, 0), (-30, 0)])
    hub["landmark"] = True
    discs = [{"id": 1, "x": 0, "y": 0, "r": 5}, {"id": 2, "x": 0, "y": 40, "r": 5}]
    assert _place(hub, discs) == []
    for name in ("gcLabelFar", "gcLabelLeads", "gcLeadSpot", "gcDrawLead"):
        assert name not in CANVAS, f"{name}: the leaders are back"


def test_an_ordinary_name_with_nothing_free_is_left_off() -> None:
    plain = _box(1, 0, 15, alts=[(0, -15), (30, 0), (-30, 0)])
    assert _place(plain, [{"id": 1, "x": 0, "y": 0, "r": 5}]) == []


def test_the_scene_resumes_its_slice_and_ranks_landmarks_in_view_first() -> None:
    more = (ROOT_JS / "graph-canvas-frame-more.js").read_text(encoding="utf-8")
    assert "f.candCap, job.slice)" in more  # L-graph-67: the placing resumes from its slice
    #: Landmarks right after the rank, from keys read once per name (L-graph-1506).
    assert "mark: landmarkIds.has(node.id) ? 0 : 1" in more and "a.rank - b.rank || a.mark - b.mark || b.links - a.links" in more
    assert "seen(node)" in more


def test_a_crowded_big_map_just_past_the_gate_keeps_a_hubs_name_to_the_crowds_length() -> None:
    body = _function(CANVAS, "gcLabelText")
    assert "GC_LABEL_ZOOM * 2" in body and "hub && !(s.transform && s.nodes && crowd()) ? 36 : 26" in body
