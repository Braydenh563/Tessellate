"""Matching records stop at the answer's own floor (L-chat-698, the owner 2026-12-16).

"golf notes" listed a third note with no golf in it beside a subject answer.
"""

from __future__ import annotations

import json
from datetime import datetime

import pytest

from tessellate.core import clock
from tessellate.entry import manager
from tests._clock import pin_clock
from tests._meaning_fake import MeaningEmbeddings

NOW = datetime(2026, 12, 6, 10, 0)

NOTES = [
    ("Golf day\n\nPlayed nine holes of golf with Dad on Saturday.", "Sport", ["golf"]),
    ("Golf clubs\n\nBought a new golf driver and a putter.", "Sport", ["golf"]),
    ("IT subjects\n\nThis semester I am doing two IT subjects, networks and databases.", "Courses & Study", ["uni"]),
    ("Groceries\n\nMilk, eggs and rice.", "Errands", []),
]


@pytest.fixture(autouse=True)
def _fixed_now(monkeypatch):
    pin_clock(monkeypatch, NOW)
    monkeypatch.setattr(clock, "today", lambda: NOW.date())


@pytest.fixture
def notebook(session):
    made = {}
    for content, category, tags in NOTES:
        entry = manager.create_entry(session, content, category_name=category, tags=tags)
        entry.created_at = entry.updated_at = NOW
        session.commit()
        made[content.split("\n", 1)[0]] = entry.id
    return made


@pytest.fixture
def meaning(app_state, notebook, session):
    """Meaning search on, with "study" leaning toward "sport": the IT-subjects note is a meaning neighbour of golf."""
    from tessellate.core import deps

    fake = MeaningEmbeddings(bleed={"study": {"sport": 0.8}})
    deps.override_ai(embeddings=fake)
    from tessellate.core.database import Entry

    for entry in session.query(Entry).all():
        fake.store_for_entry(session, entry)
    session.commit()
    return fake


def _ask(client, question):
    events = {}
    with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": False, "history": []}) as r:
        for line in r.iter_lines():
            if line.strip():
                e = json.loads(line)
                events.setdefault(e["type"], []).append(e)
    return events


def _records(events) -> set[int]:
    #: The last meta event is the column, as the page draws it.
    return {row["id"] for row in events["meta"][-1].get("raw_results") or []}


def test_records_hold_no_note_without_the_subject(client, notebook, meaning):
    out = _ask(client, "golf notes")
    ids = _records(out)
    assert {notebook["Golf day"], notebook["Golf clubs"]} <= ids
    assert not {notebook["IT subjects"], notebook["Groceries"]} & ids, ids


def _row(i, title, kind="note"):
    return {"id": i, "kind": kind, "title": title, "content": title, "category": "", "tags": []}


def test_the_floor_keeps_what_the_answer_cites_and_every_other_kind():
    from tessellate.ai import composer_records_floor

    rows = [_row(1, "Golf day"), _row(2, "Timetable"), _row(3, "Timetable too"), _row(9, "Golf plan", kind="document")]
    assert composer_records_floor.below_floor("golf notes", rows, cited={2}) == {3}


def test_the_floor_never_empties_the_column():
    from tessellate.ai import composer_records_floor

    assert composer_records_floor.below_floor("golf notes", [_row(1, "Timetable")], cited=set()) == set()
    assert composer_records_floor.below_floor("what happened", [_row(1, "Timetable")], cited={1}) == set()
