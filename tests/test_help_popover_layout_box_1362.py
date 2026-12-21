"""Source text: placeHelpPopover measures the layout box, not the scaled one (L-ui-modernisation-1362)."""

from __future__ import annotations

from tests._app_js import app_js_text


def test_help_popover_is_measured_by_its_layout_size():
    js = app_js_text()
    body = js[js.index("function placeHelpPopover("):]
    body = body[: body.index("--help-caret-x")]
    assert "const box = { width: panel.offsetWidth, height: panel.offsetHeight };" in body
    assert "panel.getBoundingClientRect()" not in body
