"""Source text: placeHelpPopover measures the layout box, not the scaled one (L-ui-modernisation-1362)."""

from __future__ import annotations

from tests._app_js import app_js_text


def test_help_popover_is_measured_by_its_layout_size():
    """A source check: the scaled rect only differs from the layout box mid-grow, which needs a real layout engine (measured by anchorsmotion.js, L-ui-modernisation-1362)."""
    js = app_js_text()
    body = js[js.index("function placeHelpPopover("):]
    body = body[: body.index("--help-caret-x")]
    assert "const bw = panel.offsetWidth, bh = panel.offsetHeight;" in body
    assert "panel.getBoundingClientRect()" not in body


def test_a_help_popover_is_placed_again_when_a_disclosure_in_it_opens():
    """One that fitted lets its overflow show, so the lines a disclosure adds ran out of its box (gaps.js, 200% text)."""
    js = app_js_text()
    at = js.index("function closeHelpPopovers(")
    wired = js[at : js.index("function wireHelpPopover(", at)]
    toggle = wired[wired.index('document.addEventListener("toggle"') :]
    assert "placeHelpPopover(entry.panel, entry.trigger)" in toggle[: toggle.index("}, true);")]
