"""Source text: the status-bar clearance and the fence ranking are layout and keyboard behaviour that only a browser measures (the 900px sweep numbers are in CHANGELOG), so these hold the source that fixes each."""

from __future__ import annotations

from pathlib import Path

from tests._app_js import app_js_text

ROOT = Path(__file__).resolve().parent.parent


def test_a_menu_below_its_opener_stops_at_the_status_bar() -> None:
    """The Documents new-type menu ran 29px under the bar at 900 high: its room below was the window's, not the bar's."""
    js = app_js_text()
    assert "const roomBelow = menuFoot() - margin - (anchor.bottom + 4);" in js
    assert js.count("function menuFoot()") == 1
    assert "const foot = menuFoot();" in js


def test_a_sheet_above_a_phone_never_sits_under_the_status_bar() -> None:
    """The intent of the 2026-12-13 finding, in the 2026-12-23 arrangement: a sheet is centred with room round it, a panel stands low and clear of the bar."""
    css = (ROOT / "frontend" / "css" / "09-editor.css").read_text(encoding="utf-8")
    sheet = css[css.index("Above a phone a sheet is a dialog like any other") :].split("}\n}", 1)[0]
    assert "min-width: 600px" in sheet and "align-items: center" in sheet and "padding: var(--space-8)" in sheet
    panel = css[css.index("Above a phone a panel read beside the page") :].split("}\n}", 1)[0]
    assert "min-width: 600px" in panel and ".sheet-overlay.sheet-panel" in panel and "padding-bottom: calc(var(--status-bar-h)" in panel


def test_the_language_typed_after_a_fence_leads_the_menu() -> None:
    """"```js" then Enter wrote json: JSON's label starts with "js", JavaScript's fence word is it."""
    js = app_js_text()
    assert "const exact = items.findIndex((row) => row.fence === typed);" in js
    assert "items.unshift(...items.splice(exact, 1));" in js
