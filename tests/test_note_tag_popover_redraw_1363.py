"""Source text: a list redraw that detaches the "+ Tag" chip closes its popover (L-ui-modernisation-1363)."""

from __future__ import annotations

from tests._app_js import app_js_text


def test_the_note_list_closes_a_popover_whose_opener_it_replaced():
    js = app_js_text()
    stray = js[js.index("function closeStrayNoteTagPopover()"):]
    stray = stray[: stray.index("\n}\n")]
    assert "!noteTagPop.anchor.isConnected" in stray and "restoreFocus: true" in stray
    assert "if (window.closeStrayNoteTagPopover) closeStrayNoteTagPopover();" in js
