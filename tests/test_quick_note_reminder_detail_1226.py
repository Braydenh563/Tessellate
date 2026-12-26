"""A reminder a quick note makes keeps who and where (free roam, 2026-12-26).

"Dinner with Sam on Friday at 7pm at Nonna's" was a reminder reading "Dinner": the reading cuts the people and the
place out of the title into their own slots, and the save dropped them.
"""

from __future__ import annotations

from tests._js_run import function, run

_DETAIL = function("quick-note.js", "quickNoteReminder.detail")
_STANDS = "const quickNoteReminder = {};"


def _said(slots: str) -> dict:
    return run(_DETAIL, _STANDS, f"return quickNoteReminder.detail({slots});")


def test_who_and_where_go_with_the_reminder():
    assert _said("{ people: [], reading: { slots: { location: \"Nonna's\", people: ['Sam'] } } }") == {"location": "Nonna's", "people": ["Sam"]}


def test_a_held_note_hands_on_what_it_kept():
    assert _said("{ title: 'Dinner', location: \"Nonna's\", people: ['Sam'] }") == {"location": "Nonna's", "people": ["Sam"]}


def test_nothing_said_sends_nothing():
    assert _said("{ title: 'Dentist', people: [], reading: { slots: {} } }") == {}
    assert _said("{ title: 'From the card' }") == {}


def test_the_row_names_the_people():
    facts = function("shell-reminders.js", "reminderItem.facts")
    assert 'reminder.people.join(", ")' in facts
