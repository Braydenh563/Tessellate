"""Every day a note names is on the Timeline (L-timeline-10050).

A note stood at its first date only, so "- [ ] Book the van by 2027-02-12" further down it was nowhere on the feed.
Each later day is a row of its own there, once a day, and says which line of the note put it there. The feed's pages,
its total and the date rail count the same rows.
"""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.core.database import Entry
from tests._clock import SUITE_NOW, pin_clock

TRIP = """# Lisbon trip
Fly out on 2027-02-20.
- [ ] Book the van by 2027-02-12
- [x] Renew the passport by 2027-01-15
Remember the van on 2027-02-12, and the flight on 2027-02-20 again.
"""


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


def _save(client, content: str) -> int:
    made = client.post("/entries", json={"content": content, "category": "Journal"})
    assert made.status_code == 201
    return made.json()["id"]


def _pages(client, ask: str, limit: int = 1000) -> tuple[list[dict], dict]:
    rows, cursor, first = [], None, None
    for _ in range(60):
        body = client.get(f"/timeline?{ask}&limit={limit}" + (f"&cursor={cursor}" if cursor else "")).json()
        first = first or body
        rows += body["rows"]
        cursor = body["next_cursor"]
        if not cursor:
            return rows, first
    raise AssertionError("the pages never end")


def test_each_day_a_note_names_has_the_note_once(client):
    note = _save(client, TRIP)
    rows, _ = _pages(client, "kind=note&days=0")
    days = sorted(row["date"] for row in rows if row["id"] == note)
    assert days == ["2027-01-15", "2027-02-12", "2027-02-20"]
    assert len({row["key"] for row in rows}) == len(rows)


def test_a_row_says_the_line_that_put_the_note_there(client):
    note = _save(client, TRIP)
    rows, _ = _pages(client, "kind=note&days=0")
    said = {row["date"]: row["names"] for row in rows if row["id"] == note}
    assert said["2027-02-12"] == "- [ ] Book the van by 2027-02-12"
    assert said["2027-01-15"] == "- [x] Renew the passport by 2027-01-15"
    assert said["2027-02-20"] == "Fly out on 2027-02-20."
    #: Of a line with two, the sentence that names the day.
    both = _save(client, "Garden jobs\n- [ ] Order seeds on 2027-04-01. Plant out on 2027-05-06.")
    said = {row["date"]: row["names"] for row in _pages(client, "kind=note&days=0")[0] if row["id"] == both}
    assert said == {"2027-04-01": "- [ ] Order seeds on 2027-04-01.", "2027-05-06": "- [ ] Plant out on 2027-05-06."}
    assert all(row["placed_by"] == "mentioned" for row in rows if row["id"] == note)


def test_a_day_the_title_itself_names_is_not_said_twice(client):
    note = _save(client, "Dentist on 2027-03-02\nBring the forms.")
    row = next(row for row in _pages(client, "kind=note&days=0")[0] if row["id"] == note)
    assert not row.get("names")


def test_the_total_the_rail_and_the_pages_hold_the_same_rows(client, session):
    for i in range(6):
        note = _save(client, f"Plan {i}\nFirst on 2027-0{i + 1}-05.\nThen on 2027-0{i + 1}-19 and on 2026-0{i + 1}-07.")
        session.get(Entry, note).created_at = datetime(2025, 1 + i, 3, 9, 0)
        session.commit()
    for i in range(5):
        session.get(Entry, _save(client, f"Plain note {i}, no day in it")).created_at = datetime(2026, 2 + i, 9, 9, 0)
        session.commit()
    whole, first = _pages(client, "days=0")
    assert first["total"] == len(whole) == sum(first["density"].values())
    for row in whole:
        assert first["density"][row["at"][:10]] >= 1
    small, _ = _pages(client, "days=0", limit=3)
    assert [row["key"] for row in small] == [row["key"] for row in whole]


def test_a_page_ends_where_its_rows_do_when_a_note_names_an_old_day(client, session):
    #: The page was read by when a note was written and its mark was the day it stands on: one written today
    #: about 2019 sent the next page past every note between.
    old = _save(client, "The house in 2019: we moved on 2019-05-04.")
    plain = [_save(client, f"Plain note {i}, no day in it") for i in range(4)]
    for i, note in enumerate(plain):
        session.get(Entry, note).created_at = datetime(2026, 2 + i, 9, 9, 0)
    session.commit()
    rows, _ = _pages(client, "kind=note&days=0", limit=2)
    assert [row["id"] for row in rows] == [*reversed(plain), old]


def test_a_window_holds_the_later_days_in_it_and_no_other(client):
    note = _save(client, TRIP)
    window = "kind=note&start=2027-02-10T00:00:00&end=2027-02-15T23:59:59"
    assert [row["date"] for row in _pages(client, window)[0] if row["id"] == note] == ["2027-02-12"]


def test_the_calendar_still_reads_the_note_once_with_its_other_days(client):
    note = _save(client, TRIP)
    rows, _ = _pages(client, "kind=note&start=2027-02-01T00:00:00&end=2027-02-28T23:59:59&also=true")
    mine = [row for row in rows if row["id"] == note]
    assert len(mine) == 1 and sorted(mine[0]["also_on"]) == ["2027-01-15", "2027-02-12"]
    #: And why each is there, for the chip on that day.
    assert set(mine[0]["also_names"]) == {"2027-01-15", "2027-02-12"}
    assert all(line and line in TRIP for line in mine[0]["also_names"].values())


def test_a_week_a_month_or_a_year_is_not_a_day_a_note_stands_on_again(client):
    note = _save(client, "Dentist on 2027-03-02.\nThe garden next month, and the shed next year.")
    rows, _ = _pages(client, "kind=note&days=0")
    assert [row["date"] for row in rows if row["id"] == note] == ["2027-03-02"]


def test_a_meeting_counts_on_its_own_day(client):
    made = client.post("/meetings", json={"title": "Planning", "when": "2031-02-03T14:00", "category": "Work"})
    assert made.status_code == 201
    assert client.get("/timeline?kind=note&days=0").json()["density"].get("2031-02-03") == 1


def test_a_private_note_keeps_its_days_to_itself(client, session):
    note = _save(client, TRIP)
    session.get(Entry, note).is_private = True
    session.commit()
    assert not [row for row in _pages(client, "days=0")[0] if row["id"] == note]
