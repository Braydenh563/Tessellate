"""L-general-463: binning the only row of a filtered list sent focus to the capture box, a text field that
keeps Ctrl+Z for itself, so the undo could not be reached. Focus now goes to the list's empty state."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_the_last_row_binned_focuses_the_lists_empty_state_before_the_capture_box():
    js = frontend_text("note-cards-late.js")
    fn = js[js.index("async function binNoteWithUndo(") :]
    fn = fn[: fn.index("const restoreIt")]
    assert '["no-match-message", "empty-message"]' in fn
    focus = fn[fn.index("(heir || empty ||") :]
    assert focus.startswith('(heir || empty || document.getElementById("capture-bar-input"))?.focus()')
    assert "empty.tabIndex = -1" in fn


def test_the_bin_is_on_the_global_undo_stack():
    js = frontend_text("note-cards-late.js")
    assert 'pushUndo("Moved a note to the bin", restoreIt, binIt)' in js
