"""The feed's first page reads the days it shows, not every date the notebook names.

A note stands on each day it names (L-timeline-10050), and at 5,000 notes naming three days each that took the first
page from 61 to 134 ms: every date was paired with its note's others to find a page of them and again to count the
date rail, and twice the rows shown were made. These pin the work, not a wall clock.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta

import pytest
from sqlalchemy import event

from tessellate.api import routes_timeline
from tessellate.core.database import Entry, EntryDate, EntryProperty
from tests._clock import SUITE_NOW, pin_clock

WRITTEN = datetime(2026, 5, 4, 9, 30)


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


def _note(session, text: str, *dates: tuple[str, str], meeting: str = "", **fields) -> Entry:  # noqa: ANN003
    entry = Entry(content=text, created_at=WRITTEN, **fields)
    session.add(entry)
    session.flush()
    for at, precision in dates:
        session.add(EntryDate(entry_id=entry.id, phrase=at, at=datetime.fromisoformat(at), precision=precision))
    if meeting:
        session.add(EntryProperty(entry_id=entry.id, key="type", value="Meeting"))
        session.add(EntryProperty(entry_id=entry.id, key="date", value=meeting, date=datetime.fromisoformat(meeting)))
    return entry


def _every_shape(session) -> None:
    """A note for each way a day can be named, a few of them on one day."""
    _note(session, "names nothing")
    _note(session, "one day", ("2026-05-10", "day"))
    _note(session, "two days", ("2026-05-10", "day"), ("2026-05-12", "day"))
    _note(session, "a day twice, once with a clock", ("2026-05-12", "day"), ("2026-05-12T15:00", "minute"))
    _note(session, "a later day twice", ("2026-05-10", "day"), ("2026-05-13", "day"), ("2026-05-13T08:00", "minute"))
    _note(session, "a loose phrase first", ("2026-05-11", "week"), ("2026-05-14", "day"))
    _note(session, "a loose phrase on a day it names", ("2026-05-14", "month"), ("2026-05-14", "day"))
    _note(session, "a loose phrase second", ("2026-05-10", "day"), ("2026-06-01", "month"))
    _note(session, "a meeting that names its own day", ("2026-05-20", "day"), ("2026-05-15", "day"), meeting="2026-05-20")
    _note(session, "a meeting on a day it does not name", ("2026-05-15", "day"), meeting="2026-05-21")
    _note(session, "in the bin", ("2026-05-10", "day"), ("2026-05-12", "day"), is_deleted=True)
    _note(session, "private", ("2026-05-10", "day"), ("2026-05-12", "day"), is_private=True)
    session.commit()


def _pages(client, **params) -> tuple[list[dict], dict]:  # noqa: ANN003
    first = client.get("/timeline", params=params).json()
    rows, page = list(first["rows"]), first
    while page["has_more"]:
        page = client.get("/timeline", params={**params, "cursor": page["next_cursor"]}).json()
        rows += page["rows"]
    return rows, first


@pytest.mark.parametrize("asked", [{"days": 0}, {"start": "2026-05-11", "end": "2026-05-14T23:59:59"}])
@pytest.mark.parametrize("limit", [1, 3, 100])
def test_the_date_rail_counts_the_rows_the_feed_shows(client, session, asked, limit):
    _every_shape(session)
    rows, first = _pages(client, kind="note", limit=limit, **asked)
    assert len({row["key"] for row in rows}) == len(rows), "a row came twice"
    assert dict(Counter(row["at"][:10] for row in rows)) == first["density"]
    assert first["total"] == len(rows)
    shown = [row["at"][:10] for row in rows]
    assert shown == sorted(shown, reverse=True)


def test_a_page_makes_no_more_rows_than_it_shows(client, session, monkeypatch):
    """Two sources of 41 notes each were placed in full, and half thrown away."""
    for i in range(90):
        day = SUITE_NOW.replace(tzinfo=None, hour=0, minute=0, second=0, microsecond=0) - timedelta(days=2 * i)
        _note(session, f"note {i}", (day.isoformat(), "day"), ((day - timedelta(days=1)).isoformat(), "day"))
    session.commit()
    made: list[int] = []
    place = routes_timeline._place_notes
    monkeypatch.setattr(routes_timeline, "_place_notes", lambda entries, *a, **k: (made.append(len(entries)), place(entries, *a, **k)))
    page = client.get("/timeline", params={"kind": "note", "days": 0, "limit": 40}).json()
    assert len(page["rows"]) == 40 and page["has_more"]
    assert sum(made) == 40


def test_a_page_of_named_days_walks_the_date_index(client, session):
    """Latest first off `ix_entry_dates_at`: no sort of every date, and no table of every note's dates built first."""
    _every_shape(session)
    seen: list[tuple] = []

    def after(_conn, _cursor, statement, parameters, *_rest):  # noqa: ANN001, ANN002
        seen.append((statement, parameters))

    engine = session.get_bind()
    event.listen(engine, "after_cursor_execute", after)
    try:
        client.get("/timeline", params={"kind": "note", "days": 0})
    finally:
        event.remove(engine, "after_cursor_execute", after)
    page = [(said, given) for said, given in seen if "ORDER BY entry_dates_1.at DESC" in said]
    assert len(page) == 1, "the page of later days is one statement"
    plan = [row[3] for row in session.connection().exec_driver_sql("EXPLAIN QUERY PLAN " + page[0][0], page[0][1])]
    assert any("ix_entry_dates_at" in step for step in plan), plan
    assert not any("TEMP B-TREE FOR ORDER BY" in step for step in plan), plan
