"""The companion's face holds still while the board under it pans or zooms (L-mindmap-24).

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
import re

from tests._app_js import frontend_text, JS_DIR

ROOT = JS_DIR.parents[1]


def _fn(src: str, head: str) -> str:
    #: The function's own closing brace: the script reads unwrapped here, the function at column 0.
    start = src.index(head)
    return src[start : src.index("\n}\n", start)]


def test_a_canvas_frame_marks_the_companion_for_the_gesture():
    body = _fn(frontend_text("avatars.js"), "function nameMarkBuddyCanvasZoom(")
    assert 'setAttribute("data-board-moving", "")' in body
    assert re.search(r'setTimeout\(\(\) => \{[^}]*removeAttribute\("data-board-moving"\)', body)
    assert "nm-buddy-canvas-moving" not in body, "a class on #nm-buddy restyles the whole figure"


def test_the_carried_rule_holds_the_face_still_for_a_canvas_gesture_too():
    css = (ROOT / "frontend" / "css" / "08-consistency.css").read_text(encoding="utf-8")
    rule = re.search(r"#nm-buddy#nm-buddy\.nm-buddy-dragging \.name-mark \*,\s*#nm-buddy#nm-buddy \.name-mark\.nm-board-held \* \{\s*animation-play-state: paused;", css)
    #: Two ids: the motion rules (`:is(... #nm-buddy .nm-live .name-mark) .nm-body`) outrank it; measured
    #: in the page, `animationPlayState` read "running" under the rule without it.
    assert rule, "the face's pause rule does not cover a canvas gesture"
    body = _fn(frontend_text("avatars.js"), "function nameMarkBuddyCanvasZoom(")
    assert 'querySelector(".name-mark")?.classList.add("nm-board-held")' in body
    assert re.search(r'setTimeout\(\(\) => \{[^}]*classList\.remove\("nm-board-held"\)', body)


def test_the_gesture_marker_on_the_companion_keys_no_style_rule():
    #: A rule keyed on a mark on `#nm-buddy` with a `*` subject invalidates its whole subtree: Atlas's figure, 1,570
    #: elements and 29ms restyled in the gesture's first frame (a trace with invalidation tracking). The mark is read
    #: by script only; the CSS hold sits on the `.name-mark` itself, so its restyle is that face's few parts.
    for path in (ROOT / "frontend" / "css").glob("*.css"):
        assert "data-board-moving" not in path.read_text(encoding="utf-8"), path.name


def test_the_gesture_holds_and_frees_atlas_loops_through_its_rest():
    body = _fn(frontend_text("avatars.js"), "function nameMarkBuddyCanvasZoom(")
    #: Once at the start (the mark going on) and once at the end (in the timer, after the mark comes off).
    assert body.count("atlasTailCalm?.rest.stir()") == 2
    assert body.index("atlasTailCalm?.rest.stir()") > body.index('setAttribute("data-board-moving", "")')
    end = re.search(r'setTimeout\(\(\) => \{[^}]*removeAttribute\("data-board-moving"\);[^}]*atlasTailCalm\?\.rest\.stir\(\)', body)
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
    beat = _head(src, "function nameMarkBuddyBeat(", 6)
    assert 'buddy.hasAttribute("data-board-moving")' in beat.split("const busy")[1].split(";")[0], beat
