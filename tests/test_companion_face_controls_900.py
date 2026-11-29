"""L-world-class-900: when the companion settles, the points under its face are asked of the page, and a control
found there is cleared (the kept boxes can be stale: a control that moved after they were read)."""

from tests._app_js import frontend_text

AV = frontend_text("avatars.js")


def _fn(name: str) -> str:
    start = AV.index(f"function {name}(")
    return AV[start : AV.index("\n}\n", start) + 3]


def test_the_face_probe_asks_five_points_of_the_face_for_a_control_that_is_not_the_companion():
    body = _fn("nameMarkBuddyFaceControls")
    assert '".nm-buddy-face"' in body and "[[0.5, 0.5], [0.3, 0.3], [0.7, 0.3], [0.3, 0.7], [0.7, 0.7]]" in body
    assert "nmb.under(" in body and "NAME_MARK_BUDDY_NEVER_COVER" in body and '"#nm-buddy"' in body
    # Stale kept boxes are measured afresh when the page says a control is under the face.
    assert "nameMarkBuddyIndexReset()" in body


def test_the_look_and_still_good_both_use_it_and_the_step_aside_clears_those_boxes():
    check = _fn("nameMarkBuddyCheck")
    assert "nameMarkBuddyFaceControls(buddy)" in check and "...under" in check
    assert "nameMarkBuddyStepAside(here, obstacles)" in check
    assert "nameMarkBuddyFaceControls(buddy).length" in _fn("nameMarkBuddyStillGood")


def test_no_new_animation_is_added_so_reduced_motion_is_whatever_the_move_already_does():
    body = _fn("nameMarkBuddyFaceControls")
    assert "animate(" not in body and "setTimeout" not in body
