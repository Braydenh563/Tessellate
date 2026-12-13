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


def test_a_hosted_sheet_rests_on_the_status_bar_above_a_phone() -> None:
    css = (ROOT / "frontend" / "css" / "09-editor.css").read_text(encoding="utf-8")
    block = css[css.index("Above a phone the status bar") :].split("}\n}", 1)[0]
    assert "min-width: 600px" in block and ".sheet-overlay.sheet-hosted" in block and "padding-bottom: var(--status-bar-h)" in block


def test_the_language_typed_after_a_fence_leads_the_menu() -> None:
    """"```js" then Enter wrote json: JSON's label starts with "js", JavaScript's fence word is it."""
    js = app_js_text()
    assert "const exact = items.findIndex((row) => row.fence === typed);" in js
    assert "items.unshift(...items.splice(exact, 1));" in js
