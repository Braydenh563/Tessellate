"""Source text: the loop is between two functions in two files (the look keeps the boxes, the beat reads them), and no
unit harness runs the page's closures; the measured run is `scratchpad/ui-sweeps/companionlife.js` plus the numbers in CHANGELOG.

L-general-113: the look found a control under the drawn face and stepped aside; the beat judged your kept spot without
that control, put it back, and the two ran 5 times a second (28 to 33ms a look), the figure jumping between two places."""

from tests._app_js import frontend_text

VIEWS = frontend_text("avatars-views.js")
PLACE = frontend_text("avatars-place.js")


def _fn(text: str, name: str) -> str:
    start = text.index(f"function {name}(")
    return text[start : text.index("\n}\n", start) + 3]


def test_the_look_keeps_the_controls_it_found_under_the_face():
    body = _fn(PLACE, "nameMarkBuddyCheck")
    assert "nmb.faceBoxes = { tab," in body and "boxes: under" in body


def test_the_beat_counts_those_boxes_and_never_rests_your_spot_over_a_control():
    body = _fn(VIEWS, "nameMarkBuddyNextSpot")
    assert "nmb.faceBoxes" in body and "NMB_FACE_BOXES_MS" in body
    # A spot with no clear place along its edge falls to the chooser, with the same boxes.
    assert "nameMarkBuddyHits(aside.x, aside.y" in body
    assert "const all = [...obstacles, ...extra];" in body and "nameMarkBuddyChoose(tab, all, near)" in body
