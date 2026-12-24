"""L-world-class-900: when the companion settles, the points under its face are asked of the page, and a control
found there is cleared (the kept boxes can be stale: a control that moved after they were read)."""

import json
import shutil
import subprocess

import pytest
from tests._app_js import frontend_text

AV = frontend_text("avatars.js")


def _fn(name: str) -> str:
    start = AV.index(f"function {name}(")
    return AV[start : AV.index("\n}\n", start) + 3]


def test_the_face_probe_asks_five_points_of_the_face_for_a_control_that_is_not_the_companion():
    body = _fn("nameMarkBuddyFaceControls")
    assert '".nm-buddy-face"' in body and "[[0.5, 0.5], [0.3, 0.3], [0.7, 0.3], [0.3, 0.7], [0.7, 0.7]]" in body
    assert "nmb.underFigure(" in body and "NAME_MARK_BUDDY_NEVER_COVER" in body and '"#nm-buddy"' in body
    # Stale kept boxes are measured afresh when the page says a control is under the face.
    assert "nameMarkBuddyIndexReset()" in body


def test_the_look_and_still_good_both_use_it_and_the_step_aside_clears_those_boxes():
    check = _fn("nameMarkBuddyCheck")
    # With the ride's clip line: a face behind the shutter is not over the bar it is carried under.
    assert "nameMarkBuddyFaceControls(buddy, cut)" in check and "...under" in check
    assert "nameMarkBuddyStepAside(here, obstacles)" in check
    assert "nameMarkBuddyFaceControls(buddy).length" in _fn("nameMarkBuddyStillGood")


def test_no_new_animation_is_added_so_reduced_motion_is_whatever_the_move_already_does():
    body = _fn("nameMarkBuddyFaceControls")
    assert "animate(" not in body and "setTimeout" not in body


def _body(name: str) -> str:
    """The function's own text, brace-matched (the closure's indentation is not a reliable end)."""
    start = AV.index(f"function {name}(")
    depth, i = 0, AV.index("{", AV.index(")", start))
    while True:
        depth += {"{": 1, "}": -1}.get(AV[i], 0)
        i += 1
        if depth == 0:
            return AV[start:i]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_face_behind_the_ride_clip_line_finds_no_control_under_it():
    # companionsmooth: a card scrolled 260px up under the bars carried the face to y 6 to 50, over the top bar's
    # tabs; the face is behind the shutter there, so those tabs are not covered and it stays on its card.
    script = (
        "const NAME_MARK_BUDDY_NEVER_COVER = 'button';\nconst innerWidth = 1440, innerHeight = 900;\n"
        # L-general-117: the look samples inside the drawn shape (the whole box unless peeking), in NMB_W x NMB_H units
        "const NMB_W = 64, NMB_H = 92;\n"
        "let resets = 0; const nameMarkBuddyIndexReset = () => { resets += 1; };\n"
        "const tab = { getBoundingClientRect: () => ({ left: 600, right: 680, top: 6, bottom: 46, width: 80, height: 40 }),"
        " closest: (s) => (s === '#nm-buddy' ? null : tab) };\n"
        "const nmb = { underFigure: (x, y) => (y < 60 ? tab : null) };\n"
        "const face = { getBoundingClientRect: () => ({ left: 600, top: 10, width: 40, height: 40 }) };\n"
        "const buddy = { querySelector: () => face, dataset: {} };\n"
        + _body("nameMarkBuddyFaceControls")
        + "\nconsole.log(JSON.stringify([nameMarkBuddyFaceControls(buddy).length,"
        " nameMarkBuddyFaceControls(buddy, 96).length, nameMarkBuddyFaceControls(buddy, 30).length, resets]));"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    drawn, cut, half, resets = json.loads(out)
    assert drawn == 1, "a drawn face over the tab covers it"
    assert cut == 0, "a face wholly behind the clip line covers nothing"
    assert half == 1, "the part of the face below the clip line still counts"
    assert resets == 2


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_title_laid_over_its_whole_card_is_under_the_face_only_in_its_own_box():
    # perchall, CI 2026-12-23: `.card-open::after` covers the card, so the page answers "the title" anywhere on it; the look
    # stepped aside from a title that was not there, again and again, and each move doubled the wait before the next.
    script = (
        "const NAME_MARK_BUDDY_NEVER_COVER = '[role=button]';\nconst innerWidth = 1440, innerHeight = 900;\n"
        "const NMB_W = 64, NMB_H = 92;\n"
        "let resets = 0; const nameMarkBuddyIndexReset = () => { resets += 1; };\n"
        "let box = { left: 20, right: 200, top: 300, bottom: 328 };\n"
        "const title = { getBoundingClientRect: () => box, closest: (s) => (s === '#nm-buddy' ? null : title) };\n"
        "const nmb = { underFigure: () => title };\n"
        "const face = { getBoundingClientRect: () => ({ left: 600, top: 300, width: 40, height: 40 }) };\n"
        "const buddy = { querySelector: () => face, dataset: {} };\n"
        + _body("nameMarkBuddyFaceControls")
        + "\nconst away = nameMarkBuddyFaceControls(buddy).length;\n"
        "box = { left: 560, right: 700, top: 300, bottom: 328 };\n"
        "console.log(JSON.stringify([away, nameMarkBuddyFaceControls(buddy).length, resets]));"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [0, 1, 1]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_hit_on_kept_boxes_is_read_again_and_a_miss_is_not():
    # The kept boxes live up to 15 seconds; cards that slid with no write to the page left them behind.
    script = (
        "let real = [], reads = 0;\nconst nmb = { x: 0, y: 0, pose: 'sit', legs: '', covers: null };\n"
        "const nameMarkBuddyNear = () => { if (!nmb.covers) { reads += 1; nmb.covers = { boxes: real }; } return nmb.covers.boxes; };\n"
        "const nameMarkBuddyHits = (x, y, pose, boxes) => boxes.length > 0;\n"
        + _body("nameMarkBuddyAskAfresh")
        + "\n"
        + _body("nameMarkBuddyCoversOne")
        + "\nconst ask = (kept, now) => { nmb.covers = kept && { boxes: kept }; real = now; reads = 0;"
        " return [nameMarkBuddyCoversOne('library', (b) => b), reads]; };\n"
        "console.log(JSON.stringify([ask([1], []), ask([1], [1]), ask([], [1]), ask(null, [1])]));"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [[False, 1], [True, 1], [False, 0], [True, 1]]
