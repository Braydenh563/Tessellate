"""Source text: the scene wiring, the leader's paint and the name cut sit inside a canvas frame no
node test can run; the placement itself is run in node below.

L-general-170: on the 417-note fixture (`scratchpad/ui-sweeps/graphlabels.js`) the ten
best-connected notes in view had no free place beside their dots, in the dense middle, and were
left unnamed (1 of 10 at the fit, 4 of 10 at 2x). Names stay off dots (INBOX 693); a landmark
with nothing free beside it or on its ring is named a little way off on a leader that crosses no
dot, else called out of the crowd, and the ten in view claim their places first.
"""
import json
from pathlib import Path

from tests.test_graph_label_clarity import CANVAS, PLACE, _box, _function, _run

FAR = "".join(_function(CANVAS, n) for n in ("gcLabelFar", "gcLabelLeads", "gcLeadSpot", "gcLabelCallouts", "gcDiscMiddle", "gcLeadHits"))
ROOT_JS = Path(__file__).resolve().parent.parent / "frontend" / "js"
# Under, above, right and left of the dot at (0, 0) taken, and the ring with them.
NEAR = [{"left": -60, "right": 60, "top": -24, "bottom": 24}]


def _place(item: dict, discs: list, far: bool) -> list:
    call = f"gcPlaceLabels({json.dumps([item])}, {json.dumps(discs)}, null, {json.dumps(NEAR)}, null, Infinity, {'gcLabelFar' if far else 'null'})"
    return _run(PLACE + FAR + f"console.log(JSON.stringify({call}))")


def test_a_landmark_with_nothing_free_near_its_dot_is_named_on_a_leader() -> None:
    hub = _box(1, 0, 15, alts=[(0, -15), (30, 0), (-30, 0)])
    hub["landmark"] = True
    discs = [{"id": 1, "x": 0, "y": 0, "r": 5}, {"id": 2, "x": 0, "y": 40, "r": 5}]
    assert _place(hub, discs, far=False) == []
    out = _place(hub, discs, far=True)
    assert len(out) == 1 and out[0]["lead"], out
    box = out[0]
    for other in NEAR:
        assert not (box["left"] < other["right"] and box["right"] > other["left"] and box["top"] < other["bottom"] and box["bottom"] > other["top"])
    # Off every dot, and the leader starts on its own dot's rim.
    for d in discs:
        nx = max(box["left"], min(d["x"], box["right"]))
        ny = max(box["top"], min(d["y"], box["bottom"]))
        assert (nx - d["x"]) ** 2 + (ny - d["y"]) ** 2 >= d["r"] ** 2
    x1, y1 = box["lead"][:2]
    assert abs((x1**2 + y1**2) ** 0.5 - 5) < 1e-6


def test_an_ordinary_name_never_goes_out_on_a_leader() -> None:
    plain = _box(1, 0, 15, alts=[(0, -15), (30, 0), (-30, 0)])
    assert _place(plain, [{"id": 1, "x": 0, "y": 0, "r": 5}], far=True) == []


def test_the_scene_passes_the_far_places_and_ranks_landmarks_in_view_first() -> None:
    more = (ROOT_JS / "graph-canvas-frame-more.js").read_text(encoding="utf-8")
    assert "f.candCap, GC.gcLabelFar, job.slice)" in more  # L-graph-67: the placing resumes from its slice
    #: Landmarks right after the rank, from keys read once per name (L-graph-1506).
    assert "mark: landmarkIds.has(node.id) ? 0 : 1" in more and "a.rank - b.rank || a.mark - b.mark || b.links - a.links" in more
    assert "seen(node)" in more


def test_the_leader_is_drawn_with_a_ring_round_its_dot() -> None:
    draw = _function(CANVAS, "gcDrawLead")
    assert "arc(" in draw and "gcTokens.muted" in draw


def test_a_crowded_big_map_just_past_the_gate_keeps_a_hubs_name_to_the_crowds_length() -> None:
    body = _function(CANVAS, "gcLabelText")
    assert "GC_LABEL_ZOOM * 2" in body and "hub && !(s.transform && s.nodes && crowd()) ? 36 : 26" in body

