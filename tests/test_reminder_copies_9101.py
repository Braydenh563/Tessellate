"""Source text: a copy of a repeating reminder keeps its left-out days, and two series under one calendar id each
keep their own (L-general-9101)."""

from __future__ import annotations

from tests._app_js import frontend_text
from tests import test_ics_skips as series_file
from tests.test_ics_skips import CHOIR, MOVED, SKIPS, _cal, _rows, _tick, _up

#: Its notebook and pinned clock.
book, _suite_clock = series_file.book, series_file._suite_clock


def _copy(client, row: dict, due: str | None = None) -> dict:
    """What Duplicate sends (`reminder-edit.js`)."""
    body = {"text": row["text"], "due_at": due or row["due_at"], "recurring": row["recurring"], "like": row["id"]}
    answer = client.post("/reminders", json=body)
    assert answer.status_code == 201, answer.text
    return answer.json()


def test_a_copy_keeps_the_days_the_series_leaves_out(book):
    _up(book, _cal(SKIPS, MOVED))
    series = next(r for r in _rows(book) if r["recurring"] == "weekly")
    copy = _copy(book, series)
    assert [_tick(book, copy["id"]) for _ in range(2)] == ["2026-08-10T17:00", "2026-08-31T17:00"]
    #: The moved time stands for the first series only: the copy's day is left out, and the export says so once.
    export = book.get("/reminders/export.ics").text
    assert export.count("RECURRENCE-ID") == 1


def test_a_copy_of_a_series_on_the_31st_still_means_the_31st(book):
    row = book.post("/reminders", json={"text": "Rent", "due_at": "2026-08-31T09:00:00Z", "recurring": "monthly"}).json()
    assert _tick(book, row["id"]) == "2026-09-30T09:00"
    short = next(r for r in _rows(book) if r["id"] == row["id"])
    copy = _copy(book, short)
    assert _tick(book, copy["id"]) == "2026-10-31T10:00"


def test_a_copy_moved_to_another_time_takes_its_own_day_of_the_month(book):
    row = book.post("/reminders", json={"text": "Rent", "due_at": "2026-08-31T09:00:00Z", "recurring": "monthly"}).json()
    _tick(book, row["id"])
    short = next(r for r in _rows(book) if r["id"] == row["id"])
    copy = _copy(book, short, "2026-10-12T09:00:00Z")
    assert _tick(book, copy["id"]) == "2026-11-12T10:00"


def test_duplicate_names_the_reminder_it_copies():
    text = frontend_text("js/reminder-edit.js")
    start = text.index("loadReminders.duplicate = async function")
    assert "like: reminder.id" in text[start : start + 900]


LUNCH = ["UID:c@x", "SUMMARY:Choir lunch", "DTSTART:20260805T120000", "RRULE:FREQ=WEEKLY"]
LUNCH_MOVED = ["UID:c@x", "SUMMARY:Choir lunch", "RECURRENCE-ID:20260812T120000", "DTSTART:20260813T120000"]
CHOIR_OFF = ["UID:c@x", "SUMMARY:Choir", "RECURRENCE-ID:20260810T180000", "DTSTART:20260810T180000", "STATUS:CANCELLED"]


def test_two_series_under_one_id_each_keep_their_own_exceptions(book):
    for order in ((CHOIR, LUNCH, LUNCH_MOVED, CHOIR_OFF), (LUNCH, CHOIR, CHOIR_OFF, LUNCH_MOVED)):
        for row in _rows(book):
            book.delete(f"/reminders/{row['id']}")
        report = _up(book, _cal(*order))
        assert not report["skipped"], report
        rows = {(r["text"], r["recurring"]): r for r in _rows(book)}
        choir, lunch = rows[("Choir", "weekly")], rows[("Choir lunch", "weekly")]
        assert _tick(book, choir["id"]) == "2026-08-17T17:00", order
        assert _tick(book, lunch["id"]) == "2026-08-19T11:00", order
        assert rows[("Choir lunch", "none")]["due_at"][:16] == "2026-08-13T11:00"
