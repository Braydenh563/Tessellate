"""Source text: the offers are drawn by the page, so pytest reads the wiring; the behaviour was measured in the app.

After Save, "Remind me Sunday 27 December 2026 at 09:00" stayed under an empty Capture box: the offers redraw on
`input`, and the save clears the box without one. The form says `reset` there, and the offers have to hear it."""

from __future__ import annotations

from tests._app_js import app_js_text


def test_a_saved_note_takes_its_offers_with_it():
    js = app_js_text()
    assert '$("capture").dispatchEvent(new Event("reset"))' in js
    assert '$("capture").addEventListener("reset", () => noteOffersClear(' in js
    clear = js.split("function noteOffersClear", 1)[1].split("\n  }\n", 1)[0]
    for part in ("clearTimeout(state.timer)", "state.seq++", 'state.text = ""', "state.done.clear()", "noteOffersDraw(state, [])"):
        assert part in clear, part
