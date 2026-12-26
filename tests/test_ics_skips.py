"""A series keeps repeating with times left out (EXDATE) or moved (RECURRENCE-ID): the dates are kept with the
reminder, passed over when it moves on, and written back out. It came in once, so the meeting never rang again."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import recognise_rules
from tessellate.repo import reminders as reminder_repo

from tests._clock import SUITE_NOW, pin_clock

# SUITE_NOW is Saturday 1 August 2026, noon UTC.
LONDON_SUMMER = 60


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


@pytest.fixture
def book(client):
    client.put("/preferences", json={"timezone": "Europe/London"})
    return client


def _cal(*events) -> str:
    out = ["BEGIN:VCALENDAR"]
    for lines in events:
        out += ["BEGIN:VEVENT", *lines, "END:VEVENT"]
    return "\r\n".join([*out, "END:VCALENDAR"])


def _up(client, body: str) -> dict:
    answer = client.post("/reminders/import.ics", files={"file": ("c.ics", body.encode(), "text/calendar")}, data={"tz_offset_minutes": str(LONDON_SUMMER)})
    assert answer.status_code == 200, answer.text
    return answer.json()


def _rows(client) -> list[dict]:
    return client.get("/reminders").json()


def _tick(client, row_id: int) -> str:
    return client.post(f"/reminders/{row_id}/complete?tz_offset_minutes={LONDON_SUMMER}").json()["due_at"][:16]


def _wipe(client) -> None:
    for row in _rows(client):
        client.delete(f"/reminders/{row['id']}")


CHOIR = ["UID:c@x", "SUMMARY:Choir", "DTSTART:20260803T180000", "RRULE:FREQ=WEEKLY"]
SKIPS = [*CHOIR, "EXDATE:20260817T180000"]
MOVED = ["UID:c@x", "SUMMARY:Choir", "RECURRENCE-ID:20260824T180000", "DTSTART:20260825T200000"]


def test_a_later_excluded_day_is_passed_over_and_the_series_goes_on(book):
    report = _up(book, _cal(SKIPS))
    assert not report["once"] and not report["skipped"]
    row, = _rows(book)
    assert row["recurring"] == "weekly" and row["due_at"][:16] == "2026-08-03T17:00"
    assert [_tick(book, row["id"]) for _ in range(3)] == ["2026-08-10T17:00", "2026-08-24T17:00", "2026-08-31T17:00"]


def test_a_moved_time_is_its_own_reminder_and_the_series_skips_the_day_it_left(book):
    report = _up(book, _cal(SKIPS, MOVED))
    assert not report["once"] and len(report["added"]) == 2
    series = next(r for r in _rows(book) if r["recurring"] == "weekly")
    moved = next(r for r in _rows(book) if r["recurring"] == "none")
    assert moved["due_at"][:16] == "2026-08-25T19:00"
    assert [_tick(book, series["id"]) for _ in range(2)] == ["2026-08-10T17:00", "2026-08-31T17:00"]


def test_the_timeline_draws_no_time_on_a_skipped_day(book):
    _up(book, _cal(SKIPS))
    answer = book.get("/timeline?scale=day&kind=reminder&start=2026-08-01&end=2026-09-01&tz=60&also=true").json()
    days = sorted({item["bucket"] for item in answer["rows"] + answer["coming"]})
    assert days == ["2026-08-03", "2026-08-10", "2026-08-24", "2026-08-31"], answer


def test_the_export_writes_the_skips_back_and_a_second_import_doubles_nothing(book):
    _up(book, _cal(SKIPS, MOVED))
    body = book.get("/reminders/export.ics").text
    assert "EXDATE;TZID=Europe/London:20260817T180000" in body and "RECURRENCE-ID;TZID=Europe/London:20260824T180000" in body
    assert "20260817T180000,20260824" not in body, "the moved day is its override, not excluded as well"
    before = sorted((r["id"], r["due_at"], r["recurring"]) for r in _rows(book))
    _up(book, body)
    assert sorted((r["id"], r["due_at"], r["recurring"]) for r in _rows(book)) == before
    _wipe(book)
    _up(book, body)
    assert sorted((r["due_at"], r["recurring"]) for r in _rows(book)) == sorted((d, rule) for _, d, rule in before)
    series = next(r for r in _rows(book) if r["recurring"] == "weekly")
    assert [_tick(book, series["id"]) for _ in range(2)] == ["2026-08-10T17:00", "2026-08-31T17:00"]
    assert book.get("/reminders/export.ics").text.count("BEGIN:VEVENT") == 2


def test_a_moved_one_deleted_here_is_written_as_an_excluded_day(book):
    _up(book, _cal(CHOIR, MOVED))
    book.delete(f"/reminders/{next(r for r in _rows(book) if r['recurring'] == 'none')['id']}")
    body = book.get("/reminders/export.ics").text
    assert "EXDATE;TZID=Europe/London:20260824T180000" in body and "RECURRENCE-ID" not in body


def test_the_same_file_again_adds_nothing_and_a_newly_cancelled_day_is_taken_in(book):
    _up(book, _cal(SKIPS, MOVED))
    again = _up(book, _cal(SKIPS, MOVED))
    assert not again["added"] and not again["updated"] and len(_rows(book)) == 2
    newer = _up(book, _cal([*CHOIR, "EXDATE:20260803T180000,20260817T180000,20260831T180000"], MOVED))
    assert not newer["added"] and len(newer["updated"]) == 1 and len(_rows(book)) == 2
    series = next(r for r in _rows(book) if r["recurring"] == "weekly")
    assert series["due_at"][:16] == "2026-08-10T17:00"
    assert [_tick(book, series["id"]) for _ in range(2)] == ["2026-09-07T17:00", "2026-09-14T17:00"]


def test_a_new_repeat_forgets_the_old_ones_skips(book):
    _up(book, _cal(SKIPS))
    row, = _rows(book)
    book.put(f"/reminders/{row['id']}", json={"recurring": "daily"})
    assert "EXDATE" not in book.get("/reminders/export.ics").text


def test_a_whole_day_series_writes_its_skips_as_days(book):
    _up(book, _cal(["SUMMARY:Camp", "DTSTART;VALUE=DATE:20260803", "DTEND;VALUE=DATE:20260805", "RRULE:FREQ=WEEKLY", "EXDATE;VALUE=DATE:20260817"]))
    assert "EXDATE;VALUE=DATE:20260817" in book.get("/reminders/export.ics").text


def test_an_older_notebook_gains_the_column_and_keeps_its_reminders(tmp_path):
    """The migration on a reminders table as the release before made it, and back."""
    import sqlite3

    from alembic import command

    from tests.test_event_columns_migration import _config, _old_database

    db = tmp_path / "old.db"
    _old_database(db)
    command.upgrade(_config(db), "head")
    con = sqlite3.connect(db)
    try:
        assert con.execute("SELECT text, skip_dates FROM reminders").fetchall() == [("call the dentist", None)]
    finally:
        con.close()
    command.downgrade(_config(db), "b3d8f1a6c2e4")
    con = sqlite3.connect(db)
    try:
        assert "skip_dates" not in {row[1] for row in con.execute("PRAGMA table_info(reminders)")}
        assert con.execute("SELECT text FROM reminders").fetchone() == ("call the dentist",)
    finally:
        con.close()


def test_a_whole_day_repeat_with_an_end_writes_its_last_day_as_a_date(book):
    """RFC 5545 3.3.10: UNTIL is the same kind of value as DTSTART."""
    _up(book, _cal(["SUMMARY:Camp", "DTSTART;VALUE=DATE:20260803", "DTEND;VALUE=DATE:20260805", "RRULE:FREQ=WEEKLY;UNTIL=20260901"]))
    rule = next(line for line in book.get("/reminders/export.ics").text.split("\r\n") if line.startswith("RRULE:"))
    assert rule.endswith("UNTIL=20260831") or rule.endswith("UNTIL=20260901"), rule


def test_one_repeat_every_time_of_it_has_the_same_phase():
    """`already_here` looks a series up by it, so two times of one series must agree whatever the rule."""
    rules = ["daily", "weekly", "monthly", "FREQ=DAILY;INTERVAL=3", "FREQ=WEEKLY;INTERVAL=2", "FREQ=WEEKLY;INTERVAL=2;BYDAY=MO,TH",
             "FREQ=MONTHLY;BYMONTHDAY=31", "FREQ=MONTHLY;INTERVAL=5", "FREQ=MONTHLY;BYDAY=2TU", "FREQ=YEARLY", "FREQ=YEARLY;INTERVAL=4;BYMONTHDAY=29"]
    for rule in rules:
        for start in (datetime(2026, 1, 31, 9), datetime(2024, 2, 29, 9), datetime(2026, 8, 4, 23, 30), datetime(2026, 12, 30, 0, 5)):
            at = first = recognise_rules.next_occurrence(rule, start, start.day)
            for _ in range(60):
                at = recognise_rules.next_occurrence(rule, at, start.day)
                assert recognise_rules.phase(rule, at) == recognise_rules.phase(rule, first), (rule, start, at)


def test_many_series_of_one_name_are_looked_up_not_walked(book, monkeypatch):
    """1000 weekly "Standup" series at their own times took 8 s: every one was walked against every other."""
    walked = []
    real = reminder_repo.next_due
    monkeypatch.setattr(reminder_repo, "next_due", lambda *args: walked.append(1) or real(*args))
    events = [["SUMMARY:Standup", f"DTSTART:2027{1 + i // 50:02d}04T{i % 24:02d}{i % 60:02d}00", "RRULE:FREQ=WEEKLY"] for i in range(200)]
    assert len(_up(book, _cal(*events))["added"]) == 200
    assert len(_up(book, _cal(*events))["added"]) == 0
    assert len(walked) < 400, len(walked)


@pytest.mark.parametrize("due,rule", [("2027-01-31T09:00:00", "monthly"), ("2027-01-30T09:00:00", "monthly"), ("2026-09-29T09:00:00", "monthly"),
                                      ("2027-01-31T09:00:00", "FREQ=MONTHLY;BYMONTHDAY=31"), ("2027-01-15T09:00:00", "monthly")])
def test_a_monthly_repeat_comes_back_as_it_was_written(book, due, rule):
    made = book.post("/reminders", json={"text": "Rent", "due_at": due, "recurring": rule})
    assert made.status_code in (200, 201), made.text
    body = book.get("/reminders/export.ics").text
    _up(book, body)
    assert [row["recurring"] for row in _rows(book)] == [rule]
    _wipe(book)
    _up(book, body)
    (row,) = _rows(book)
    assert (row["recurring"], row["due_at"][:10]) == (rule, due[:10])
