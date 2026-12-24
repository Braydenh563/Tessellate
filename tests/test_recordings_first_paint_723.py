"""Source text: L-chat-723, the owner 2026-12-14: "the main body of the recordings tab when it is empty sometimes takes a
second or two to appear with it initially just being the top bar".

Measured (scratchpad sweep `rec723.js`, a cold tab open, the list request held 1500 ms): the first body paint came
1577 ms after the press while the bar stood at 15 ms; with the skeleton drawn at the press the body is on screen at
the bar's frame (16 to 27 ms, dark and light, with no delay and with 1500 ms) and the list settles to the empty card."""

from __future__ import annotations

import re

from tests._app_js import frontend_text


def test_the_tab_press_paints_the_skeleton_before_the_module_and_the_request():
    js = frontend_text("library-selectbars.js")
    press = js.split('targetId === "library-view-recordings"', 1)[1].split("}", 1)[0]
    assert press.index('showSkeletons($("recordings-list"), 3, "li"') < press.index('ensureModule("meetings")')


def test_the_render_clears_the_skeleton_on_both_outcomes():
    js = frontend_text("meetings-recordings.js")
    render = js.split("async function renderRecordings()", 1)[1].split("//: **A redrawn list keeps its place**", 1)[0]
    assert len(re.findall(r"clearSkeletons\(list\)", render)) == 2
    assert render.index("clearSkeletons(list)") < render.index("list.replaceChildren(failed)")
    assert render.rindex("clearSkeletons(list)") < render.index("list.replaceChildren(...rows.map((rec) => recordingRowAgain(rec, before)))")
