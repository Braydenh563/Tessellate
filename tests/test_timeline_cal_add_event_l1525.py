"""Source text: the add sheet is browser code, so its path is read from the script text and the API is asserted for the row it writes (L-timeline-1525).

It used to make a meeting note plus a linked reminder. Now one path: the
compose form's writer (`addReminder` with the event fields), the fields built
by `snoozeReminderTo.event.build`, shared with the compose form.
"""

from __future__ import annotations

from tests.test_reminder_events_api import _event, fixed_clock  # noqa: F401

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ADD = (ROOT / "frontend/js/timeline-cal-add.js").read_text()
EDIT = (ROOT / "frontend/js/reminder-edit.js").read_text()


def _event_fn() -> str:
    start = ADD.index("async function timelineCalAddEvent")
    return ADD[start : ADD.index("\n  }\n", start)]


def test_the_event_tab_is_one_reminder_write():
    """One writer: the tab goes through addReminder and the shared builder, and nothing of the meeting-note path remains."""
    body = _event_fn()
    assert "addReminder(" in body and "snoozeReminderTo.event.build(" in body
    for gone in ("/meetings", "/entries/", "pushRoutePairUndo", "refreshEntries", "entry_id"):
        assert gone not in ADD, f"the meeting-note path is replaced, not kept beside: {gone}"


def test_the_tab_offers_end_place_and_people_not_a_reminder_checkbox():
    """The tab's fields are the event kind's own; the old remind checkbox has no meaning when the event is the reminder."""
    for field in ("form.endDate", "form.endTime", "form.place", "form.people"):
        assert field in ADD
    assert "form.remind" not in ADD and "Remind me at the start" not in ADD


def test_the_compose_form_and_the_sheet_share_one_builder():
    """Replace, do not layer: the compose form's fields() delegates to the builder the sheet calls."""
    assert "build(startValue" in EDIT
    fields = EDIT[EDIT.index("    fields(startValue)") :]
    assert "eventFold.build(" in fields.split("reset()")[0], "the compose form's fields() delegates to build, no second copy"


def test_the_help_says_an_event_is_a_reminder_with_an_end():
    """Help moves with the UI (standing order 13): no copy still says an event is a meeting note."""
    index = (ROOT / "frontend/index.html").read_text()
    topics = (ROOT / "src/tessellate/ai/help_topics_more_gaps_late.py").read_text()
    assert "an event is a meeting note" not in index
    assert "(a\n" not in topics.split("or press Add or N")[1][:200] and "meeting note) there" not in topics
    assert "An event is a reminder with an end" in topics


def test_an_event_written_by_the_tab_is_one_reminder_row(client):
    """The body the tab sends: kind, end, place and people on the reminder itself, and no note beside it."""

    before = len(client.get("/entries").json()) if client.get("/entries").status_code == 200 else 0
    made = _event(client, text="Lunch", end_at="2026-12-22T13:00:00Z").json()
    assert (made["kind"], made["location"], made["people"]) == ("event", "The Corner Cafe", ["Sam", "Priya"])
    after = len(client.get("/entries").json()) if client.get("/entries").status_code == 200 else 0
    assert after == before
