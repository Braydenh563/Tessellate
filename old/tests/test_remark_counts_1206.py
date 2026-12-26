"""Every number a companion remark says is counted, never read off a capped scan (L-chat-312).

Fable backend audit, 2026-12-06: a remark said "121 notes this week" while 642
had been written that day; the remarks read the newest 120 notes and counted
those. The week's total, its biggest category and the four-week patterns are
now COUNT queries.

Fixed clock: Sunday 6 December 2026, 10:00.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta

import pytest

from tessellate.core.database import Category, Entry
from tests._clock import pin_clock

NOW = datetime(2026, 12, 6, 10, 0)
WEEK = 150  # more than the 120 newest notes the voice reads
MONTH = 160  # forty a week for four weeks: the newest 120 cover three of them


@pytest.fixture(autouse=True)
def _fixed_now(monkeypatch):
    pin_clock(monkeypatch, NOW)


@pytest.fixture
def busy_week(session):
    uni = Category(name="Uni")
    session.add(uni)
    session.flush()
    for i in range(WEEK):
        made = NOW - timedelta(days=i % 3, minutes=i)
        session.add(Entry(content=f"Lecture {i}\n\nRevision for the cloud exam, part {i}.", created_at=made, updated_at=made,
                          category_id=uni.id if i % 3 else None, tags=json.dumps(["revision"])))
    session.commit()


@pytest.fixture
def busy_month(session):
    for i in range(MONTH):
        made = NOW - timedelta(days=i % 28, minutes=i)
        session.add(Entry(content=f"Lecture {i}\n\nRevision for the cloud exam, part {i}.", created_at=made, updated_at=made,
                          tags=json.dumps(["revision"])))
    session.commit()


def _remark(client, kind: str) -> dict:
    found = [r for r in client.get("/insights/remarks").json()["remarks"] if r["kind"] == kind]
    assert found, kind
    return found[0]


def test_the_week_count_is_every_note_written_this_week(client, busy_week):
    said = _remark(client, "week")["text"]
    assert "150 notes this week" in said, said


def test_the_patterns_count_every_note_in_the_four_weeks(client, busy_month):
    said = " ".join(r["text"] for r in client.get("/insights/remarks").json()["remarks"] if r["kind"] == "pattern")
    numbers = re.findall(r"(\S+) of your notes in the last four weeks", said)
    assert numbers and all(n == str(MONTH) for n in numbers), said


def test_the_pure_voice_takes_the_counts_it_is_given():
    from datetime import date

    from tessellate.ai import composer_voice

    notes = [{"id": i, "content": f"Note {i}\n\nText.", "created_at": "2026-12-05", "tags": [], "category": ""} for i in range(1, 4)]
    counts = composer_voice.Counts(week=642, week_by_category={})
    said = [r["text"] for r in composer_voice.remarks(notes, today=date(2026, 12, 6), counts=counts) if r["kind"] == "week"]
    assert said and "642 notes this week" in said[0], said
