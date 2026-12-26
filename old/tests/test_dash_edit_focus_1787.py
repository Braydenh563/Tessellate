"""Source text: the cost is a forced style and layout only a trace sees, so the handler is read for where it focuses.

L-general-1787: Edit layout and Done focused their target right after `await renderDashboard()`. A focus asks
whether the element is rendered, so it styled and laid out the whole rebuilt dashboard, forced (2560x1504 dpr 2
at 4x: entering 27 to 52ms, Done 14 to 29ms; none after). Both focuses now run in a task after the next frame,
and only if focus is where the render left it.
"""

from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js" / "dashboard-focus.js"


def _handler():
    text = JS.read_text(encoding="utf-8")
    start = text.index('$("dash-edit").addEventListener("click"')
    return text[start : text.index("\n  });\n", start)]


def test_edit_layout_focus_waits_for_a_drawn_frame():
    body = _handler()
    after = body[body.index("await renderDashboard();") :]
    refocus = after.index("const refocus = (go) => afterFrames(() => setTimeout(")
    assert ".focus(" not in after[:refocus], "a focus before the deferred one forces the rebuilt grid's layout"
    for call in ('$("dash-customise")?.querySelector("button")?.focus()', '$("dash-edit")?.focus({ preventScroll: true });'):
        at = after.index(call)
        assert after.rindex("refocus(", 0, at) > refocus, call

def test_a_focus_moved_meanwhile_is_kept():
    body = _handler()
    assert "const was = document.activeElement;" in body
    assert "if (!at || at === was || at === document.body) go();" in body
