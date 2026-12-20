"""A template zone's sub-writing edit keeps its text and undoes (L-whiteboard-155).

Measured in the running app on a placed Project brief and on a plain tinted frame:
type, Enter or click away, reopen, undo, redo, an emptied line, a reload; the
text, the undo and the saved row agreed every time. These pins keep the three
parts that make that true: the undo step is recorded before the change, the
hint path hides an emptied line rather than refusing it, and the edit repaints.
"""

from tests._app_js import frontend_text

SOURCE = frontend_text("whiteboard-frames.js")


def _edit_body() -> str:
    start = SOURCE.index("function wbEditFrameTitle")
    return SOURCE[start : SOURCE.index("function wbBuildFrame", start)]


def test_undo_is_recorded_before_the_text_changes():
    body = _edit_body()
    assert body.index("wbPushUndo(") < body.index("frame.data = {")


def test_an_emptied_hint_is_removed_not_refused():
    body = _edit_body()
    assert "(!name && !isHint)" in body
    assert "delete frame.data.hint" in body


def test_the_edit_repaints_and_saves():
    body = _edit_body()
    assert "_wbPaintKey = null" in body
    assert "wbSaveObject(frame)" in body
