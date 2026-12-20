"""Source text: the file picker is a browser dialog that opens only inside a click's user activation,
which no unit test can hold; the sweep `scratchpad/ui-sweeps/attachpick727.js` measures the dialog.

L-chat-727: the capture bar's attach button did nothing on the first click. The click loaded the
card's file, then the stage's file, and only then called `input.click()`; by then the activation
was spent and the browser refused the picker (measured: no filechooser event within 4 s). The
picker now opens in the click handler, from boot code, and the lazy files load after a choice.
"""

from __future__ import annotations

import re

from tests._app_js import frontend_text

NOTES = frontend_text("notes-list.js")
CARD = frontend_text("capture-card.js")
STAGE = frontend_text("capture-stage.js")


def _pick() -> str:
    start = NOTES.index("function captureBarPick(bar)")
    return NOTES[start : NOTES.index("function captureBar(bar)", start)]


def test_the_click_handler_opens_the_picker_before_anything_is_awaited():
    row = NOTES[NOTES.index("function captureBar(bar)") :]
    row = row[: row.index("onSurface(")]
    assert row.index("captureBarPick(bar)") < row.index('ensureModule("captureCard")')


def test_the_picker_is_clicked_outside_every_await():
    body = _pick()
    listener = body[body.index('addEventListener("change"') : body.index("bar.appendChild(input)")]
    outside = body.replace(listener, "")
    assert "input.click()" in outside and "await" not in outside
    assert "input.click()" not in listener


def test_a_choice_loads_the_card_and_stages_every_file():
    body = _pick()
    for step in ('ensureModule("captureCard")', "/js/capture-stage.js", "openCaptureCard(", "mountCaptureStage()", "addCaptureFiles(files)"):
        assert step in body, step
    assert body.index("mountCaptureStage()") < body.index("addCaptureFiles(files)")
    assert "multiple: true" in body


def test_no_lazy_file_clicks_a_file_input_after_a_load():
    """The path that could not work is gone, not kept beside the one that does."""
    assert not re.search(r"function mountCaptureStage\(\w+", STAGE)
    assert not re.search(r"function openCaptureCard\(from,", CARD)
    assert "capture-bar-picture" not in CARD


def test_the_picker_takes_the_one_accept_list():
    assert "input.accept = window.ATTACH_ACCEPT" in _pick()
