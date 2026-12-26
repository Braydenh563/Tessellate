"""Source text: layout and placement are measured in a browser the suite does not run (probe numbers below); the rule is held as its CSS or JS text. L410: Recent places opened from the phone bar's sheet anchors to Back.

Measured at 390 (probe nh.js): the bar's history button has no box there, so
the menu went to x=0 with an inline bottom of 848px. Anchored to Back it lands
at 81,54, under the header, where the long press puts it.

The rule moved with L-ui-modernisation-6975: on a computer the button is a row
of the status bar's own menu, so that menu's opener is asked first. A phone
draws no such opener, so Back is still where it lands there."""

from tests._app_js import JS_DIR, app_js_text


def test_an_undrawn_opener_falls_back_to_back():
    """Source text: openNavHistoryMenu swaps a boxless anchor for the bar's ⋯, then #status-back, whichever is drawn."""
    js = (JS_DIR / "nav-history.js").read_text(encoding="utf-8")
    body = js.split("renderNavHistoryMenu.place = (menu, anchorEl) => {", 1)[1].split("\n  };\n", 1)[0]
    assert "renderNavHistoryMenu.place(menu, anchorEl)" in app_js_text()
    assert 'if (!anchorEl?.getClientRects().length) anchorEl = [$("status-more"), $("status-back")].find((button) => button?.getClientRects().length)' in body
    assert body.index('$("status-back")') < body.index("anchorEl.getBoundingClientRect()")
