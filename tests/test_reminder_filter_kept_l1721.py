"""Source text: a reload against a served app is a sweep, not a unit test; L-timeline-1721, the Reminders filter (Open, All, Done) is remembered.

Driven on a served app: Done picked, the page reloaded, Reminders opened ->
`reminderFilter` "done" and the Done chip pressed (it came back on Open before).
The Library's sort and the Timeline's view were already kept the same way.
"""

from tests._app_js import app_js_text


def _wiring() -> str:
    text = app_js_text()
    start = text.index('document.querySelectorAll("#reminder-filter button")') - 600
    return text[start : start + 1400]


def test_filter_is_read_back_and_drawn_pressed():
    body = _wiring()
    assert 'prefs.get("reminder-filter", null)' in body
    assert 'setActiveChoice(button, button.dataset.filter === reminderFilter)' in body


def test_a_pick_is_saved():
    assert 'prefs.set("reminder-filter", reminderFilter)' in _wiring()


def test_a_stored_value_is_checked_before_use():
    assert '["open", "all", "done"].includes(keptFilter)' in _wiring()
