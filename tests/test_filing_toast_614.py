"""Source text: the toast is drawn in the browser (the row's app run measured its buttons); this
keeps the two callers on the one list, and the toast able to take more than one extra button."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_the_toast_and_the_saved_line_read_the_one_list():
    """Source text: both places call `filingChoices`, so they cannot offer different categories."""
    text = frontend_text("capture-save.js")
    assert "for (const choice of filingChoices(status)) {" in text
    assert "{ also: filingChoices(status).slice(0, 3) }" in text


def test_a_toast_takes_a_list_of_extra_buttons():
    """Source text: `also` as a list, each with its tooltip."""
    assert "for (const more of [opts.also || []].flat())" in frontend_text("status.js")
