"""Source text: the hold is a CSS rule and a gesture mark set in script, and a frame-rate effect a unit test cannot see; mapperf measures it.

The companion's face holds still while the board under it pans or zooms (L-mindmap-24).

mapperf at 500 topics with the companion on: its idle animations (breathe, float, body, blinks)
restyled 137 times in a 30-step pan and the worst pan step went from 35 to 42ms (off) to 94 to
103ms (on). A pan or zoom frame marks it for the gesture, and the rule that already holds the face
still while it is carried holds it then too.

Atlas draws no `.name-mark`, and with it on mapperf's worst 500-topic pan step read 196 to 343ms (off:
27 to 46ms; CI failed the 50ms bar on unrelated PRs). Its loops are paused and played by script
(`atlasTailCalm.rest`), which outranks `animation-play-state`, and the pan's pointer moves woke them:
a board gesture now counts as rest, and its start and end run the rest's wakers. The mark is an
attribute, not a class: a class on `#nm-buddy` restyled the whole figure (15 to 28ms a toggle, measured
against 2ms for an unused class and 0ms for the attribute), since many rules key on its classes.
"""
from tests._app_js import raw_with_pieces
import re

from tests._css_paths import FORMER_08, sheets  # 08-consistency.css was dissolved (UI plan 13b)

from tests._app_js import frontend_text, JS_DIR

ROOT = JS_DIR.parents[1]


def _fn(src: str, head: str) -> str:
    #: The function's own closing brace: the script reads unwrapped here, the function at column 0.
    start = src.index(head)
    return src[start : src.index("\n}\n", start)]


def test_a_canvas_frame_marks_the_companion_for_the_gesture():
    body = _fn(frontend_text("avatars.js"), "function nameMarkBuddyBoardMoves(")
    assert 'setAttribute("data-board-moving", "")' in body
    assert re.search(r'setTimeout\(\(\) => \{[^}]*removeAttribute\("data-board-moving"\)', body)
    assert "nm-buddy-canvas-moving" not in body, "a class on #nm-buddy restyles the whole figure"


def test_the_carried_rule_holds_the_face_still_for_a_canvas_gesture_too():
    css = sheets(*FORMER_08)
    #: One selector for the carry and the gesture (the universal bucket's cap): the same elements, specificity 2,2,0.
    rule = re.search(r"#nm-buddy#nm-buddy :is\(\.nm-buddy-dragging \.name-mark, \.name-mark\.nm-board-held\) \* \{\s*animation-play-state: paused;", css)
    #: Two ids: the motion rules (`:is(... #nm-buddy .nm-live .name-mark) .nm-body`) outrank it; measured
    #: in the page, `animationPlayState` read "running" under the rule without it.
    assert rule, "the face's pause rule does not cover a canvas gesture"
    body = _fn(frontend_text("avatars.js"), "function nameMarkBuddyBoardMoves(")
    #: Not Atlas's face (`.atl-face`): its loops are held by its rest, and the class restyled its whole face for nothing.
    assert 'querySelector(".name-mark:not(.atl-face)")?.classList.add("nm-board-held")' in body
    assert re.search(r'setTimeout\(\(\) => \{[^}]*querySelector\("\.name-mark:not\(\.atl-face\)"\)\?\.classList\.remove\("nm-board-held"\)', body)


def test_the_gesture_marker_on_the_companion_keys_no_style_rule():
    """Source text: the cost is a Blink invalidation set, which no test here can run; only the stylesheets' text can show that no rule keys on the attribute."""
    #: A rule keyed on a mark on `#nm-buddy` with a `*` subject invalidates its whole subtree: Atlas's figure, 1,570
    #: elements and 29ms restyled in the gesture's first frame (a trace with invalidation tracking). The mark is read
    #: by script only; the CSS hold sits on the `.name-mark` itself, so its restyle is that face's few parts.
    for path in (ROOT / "frontend" / "css").glob("*.css"):
        assert "data-board-moving" not in path.read_text(encoding="utf-8"), path.name


def test_the_gesture_holds_and_frees_atlas_loops_through_its_rest():
    body = _fn(frontend_text("avatars.js"), "function nameMarkBuddyBoardMoves(")
    #: Once at the start (the mark going on), at once; at the end (in the timer, after the mark comes off) through the
    #: rest's short wait (`soon`), so a gesture that follows within it holds the loops without playing them between.
    assert body.count("atlasTailCalm?.rest.stir()") == 1 and body.count("atlasTailCalm?.rest.soon()") == 1
    assert body.index("atlasTailCalm?.rest.stir()") > body.index('setAttribute("data-board-moving", "")')
    end = re.search(r'setTimeout\(\(\) => \{[^}]*removeAttribute\("data-board-moving"\);[^}]*atlasTailCalm\?\.rest\.soon\(\)', body)
    assert end, "the end of the gesture does not free the held loops"


def _head(src: str, head: str, lines: int = 8) -> str:
    start = src.index(head)
    return "\n".join(src[start:].split("\n")[:lines])


def test_its_looks_wait_out_a_board_gesture():
    #: The press that picked the pan tool queued a perch check and a dodge look; they landed mid-pan and read a
    #: box per control on a 500-topic board (`nameMarkBuddyObstacles`, 44ms at 1x in a CPU profile): with the
    #: hold, they were most of mapperf's worst pan step. They ask again once the board is still.
    src = frontend_text("avatars.js")
    check = _head(src, "function nameMarkBuddyCheck(")
    assert re.search(r'hasAttribute\("data-board-moving"\)\)\s*\{\s*setTimeout\(queueNameMarkBuddyCheck, \d+\);\s*return;', check), check
    dodge = _head(src, "function nameMarkBuddyDodge(", 12)
    assert re.search(r'nmb\.flight \|\| buddy\.classList\.contains\("nm-buddy-dragging"\) \|\| buddy\.hasAttribute\("data-board-moving"\)', dodge), dodge
    #: And its beat (a placement: 52ms of a pan step in the next profile) counts a board gesture as busy.
    beat = _head(src, "function nameMarkBuddyBeat(", 30)
    assert 'buddy.hasAttribute("data-board-moving")' in beat.split("const busy")[1].split(";")[0], beat


def test_the_press_that_starts_a_pan_marks_it_too():
    """Source text: the d3 zoom wiring and the lazy bundle's export list need the whole board and page to run; mapperf measures the effect."""
    #: The first zoom frame comes after the first move; a beat queued by the press before it read every control on the
    #: board in between (a CPU profile of the pan's first 120ms: 20ms of `nameMarkBuddyObstacles` under the beat).
    wb = frontend_text("whiteboard.js")
    assert re.search(r'\.on\("start\.companionstill", \(\) => \{?\s*if \(charactersLoaded\) (window\.)?nameMarkBuddyBoardMoves(\?\.)?\(\)', wb)  # the window form since f2cc5506; the export is checked below
    zoom = _head(frontend_text("avatars.js"), "function nameMarkBuddyCanvasZoom(", 8)
    assert "nameMarkBuddyBoardMoves();" in zoom
    #: avatars.js is a lazy bundle: what whiteboard.js calls must be on `window`, or the typeof guard skips it silently.
    #: Each piece of the split bundle exports its own names; any of them may hold it.
    exported = " ".join(re.findall(r"Object\.assign\(window, \{([^}]*)\}\);", raw_with_pieces("avatars.js")))
    assert re.search(r"\bnameMarkBuddyBoardMoves\b", exported)


def test_its_attention_is_let_go_once_the_board_is_still():
    #: Letting go of the pointer takes `nmb-attend` off `#nm-buddy` and resets its `--nmb-*` properties: the whole
    #: figure restyles. Its timer (1.2 to 2.4s after the pointer moved away) landed in a pan's first step at random
    #: (a mutation log of mapperf's first 300ms; worst steps 43 to 131ms with Atlas on).
    rel = _head(frontend_text("avatars.js"), "function nameMarkBuddyRelease(", 12)
    assert re.search(r'if \(buddy\?\.hasAttribute\("data-board-moving"\)\) \{\s*nmb\.releaseTimer = setTimeout\(nameMarkBuddyRelease, \d+\);\s*return;', rel), rel


def test_the_pointer_over_a_moving_board_is_not_followed():
    #: A pan's pointer is the board's, not something to look at: each sample aimed the eyes and leaned the body, and
    #: those eased transitions repainted the figure through the gesture (mapperf zoom steps 58 to 66ms, 15 to 34 off).
    notice = _head(frontend_text("avatars.js"), "function nameMarkBuddyNotice(", 4)
    assert re.search(r'if \(!buddy \|\| [^\n]*buddy\.hasAttribute\("data-board-moving"\)\) return;', notice), notice


def test_atlas_arms_hold_under_a_board_gesture_even_when_they_turn_fast():
    """The rig draws every frame while a shoulder turns fast (L-general-89); under a board gesture it holds instead.

    With that change merged, mapperf's first 500-topic zoom step read 44 to 60ms with Atlas (22 to 25 without):
    the rig redrew the body through the gesture. The hold is checked before the fast-shoulder path, so a fast
    arm cannot draw over it, and a walk still draws (its legs carry it across the board).
    """
    # The hold is `atlasRigFrame.boardHeld` (the function-size cap), OR'd into the gap test's condition: a fast
    # shoulder only clears the gap clause, so it cannot draw over the hold.
    js = frontend_text("atlas-motion.js")
    body = _fn(js, "function atlasRigFrame(")
    assert 'atlasRigFrame.boardHeld = (buddy) => buddy.hasAttribute?.("data-board-moving") && !buddy.classList.contains("nmb-walking");' in js, "the rig does not hold under a board gesture"
    gate = re.search(r"if \(live && buddy && \(\(rig\.at && [^\n]*!rig\.fast[^\n]*\) \|\| atlasRigFrame\.boardHeld\(buddy\)\)\) \{\s*atlasRigFrame\.again\(rig\);\s*return;", body)
    assert gate, "the fast-shoulder path runs before the board hold"
