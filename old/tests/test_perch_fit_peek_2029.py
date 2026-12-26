"""Source text: the 3 s flip and the 14 px lift show only in the running app (numbers below). L-ui-modernisation-2029: a fitted companion is re-chosen at its own size, and a tuck behind the bottom bar is not clamped up.

Driven at 1093x614 with 52 notes (scratchpad/ui-sweeps/perchwords.js, library scroll 101): the beat re-placed it every 3 s,
fit 0.75 then 1.0 at the same spot, and the move clamped the tuck's y 536 to 522 (innerHeight - NMB_H), so it stood 14 px
higher than the chooser measured: 42 px of words chosen, 768 settled. After: scale stays 0.75, 57 px settled, 7 bad of 38 to 6.
"""
from pathlib import Path

from tests._app_js import app_js_text

JS = app_js_text()
ROOT = Path(__file__).resolve().parents[1]


def test_choose_runs_at_its_own_size_when_standing_fitted():
    place = (ROOT / "frontend/js/avatars-place.js").read_text()
    head = place[place.index("function nameMarkBuddySpotAtOwnSize(") :]
    head = head[: head.index("\n  }\n")]
    assert "K.nameMarkBuddyScaleSaved()" in head and "nmb.scale = own;" in head
    assert "nmb.scale = was.scale;" in head, "the size is put back whatever the pick returns"
    assert "nameMarkBuddySpotAtOwnSize(tab, near), instant" in place


def test_a_peek_tuck_is_not_clamped_to_the_window_box():
    travel = (ROOT / "frontend/js/avatars-travel.js").read_text()
    assert 'innerHeight - NMB_H * Number(spot.legs !== "peek")' in travel
    place = (ROOT / "frontend/js/avatars-place.js").read_text()
    assert 'nmb.y > innerHeight - NMB_H * Number(nmb.legs !== "peek")' in place, "still-good accepts a tuck below the box"
    assert JS


def test_a_resting_choice_is_measured_by_every_line_not_samples():
    """Dashboard 0 (24 px), Library 68 (303 px) and 101 (42 px) were chosen by the chooser itself as clean: the five-point count read the block under a point and missed the words; the dense count reads every line. perchwords 1093x614, 52 notes: 6 bad of 38 before, 0 after."""
    shape = (ROOT / "frontend/js/avatars-shape.js").read_text()
    assert "function nameMarkBuddyDenseWords(tab, x, y, pose, legs" in shape
    spots = (ROOT / "frontend/js/avatars-spots.js").read_text()
    assert "nameMarkBuddyDenseWords(tab, perch.x, perch.y, perch.pose, perch.legs)" in spots
    assert "nameMarkBuddyCleanAnywhere(tab, obstacles) || fewest" in spots, "over words it reads on for a clean place"
    state = (ROOT / "frontend/js/avatars-state.js").read_text()
    assert "K.nameMarkBuddyDenseWords(tab, perch.x" in state, "the window's small perch is dense-checked too"
