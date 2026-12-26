"""L-chat-719: the composer reads meaning as well as words (the owner, 2026-12-14: "the composer and stuff
doesnt take into account or correctly integrate match by meaning").

A 24-question battery over a small notebook, model off, with a fake embedder that reads four concepts
(`tests/_meaning_fake.py`). Two numbers, as on the ledger row: answers whose first cited source is the top
meaning match, and answers with no records while a meaning match exists."""

from __future__ import annotations

import json
from datetime import datetime

import pytest

from tessellate.core import clock
from tessellate.entry import manager
from tests._clock import pin_clock
from tests._meaning_fake import MeaningEmbeddings

NOW = datetime(2026, 12, 6, 10, 0)

#: title, body, the concept it is near (None: near none of the four).
NOTES = [
    ("Clubs", "Bought a driver and a putter on Saturday.", "sport"),
    ("Subjects", "Networks and databases are my classes on Tuesday.", "study"),
    ("Snipdeck", "Snipdeck playtest went fine, no crashes.", "tech"),
    ("Groceries", "Milk, eggs and rice for the week.", "shop"),
    ("Dentist", "Dentist on Friday at 3pm with Dr Lee.", None),
    ("Run", "Ran 8 km on Sunday, felt good.", None),
    ("Birthday", "Mum's birthday dinner is on the 14th.", None),
    ("Car service", "Car service booked for 11 January.", None),
]

TOPICS = {
    "sport": ["golf", "holes", "golf holes", "my golf", "putter", "driver"],
    "study": ["uni", "university", "semester", "timetable", "lectures", "classes"],
    "tech": ["windows", "registry", "hotkeys", "playtest", "snipdeck", "reg"],
    "shop": ["milk", "eggs", "rice", "milk and rice", "eggs and rice", "milk eggs"],
}
ASKS = {concept: [f"what do I know about {t}" for t in topics] for concept, topics in TOPICS.items()}


@pytest.fixture
def notebook(app_state, session, monkeypatch):
    from tessellate.core import deps
    from tessellate.core.database import Entry

    pin_clock(monkeypatch, NOW)
    monkeypatch.setattr(clock, "today", lambda: NOW.date())
    made = {}
    for title, body, _ in NOTES:
        entry = manager.create_entry(session, f"{title}\n\n{body}")
        entry.created_at = entry.updated_at = NOW
        session.commit()
        made[title] = entry.id
    fake = MeaningEmbeddings()
    deps.override_ai(embeddings=fake)
    for entry in session.query(Entry).all():
        fake.store_for_entry(session, entry)
    session.commit()
    return made


def _ask(client, question):
    events = {}
    with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": False, "history": []}) as r:
        for line in r.iter_lines():
            if line.strip():
                e = json.loads(line)
                events.setdefault(e["type"], []).append(e)
    return events


def measure(client, notebook) -> dict:
    """{"first_is_top": n, "no_records": n, "asked": n, "misses": [...]} over the battery."""
    by_concept = {c: notebook[t] for t, _, c in NOTES if c}
    first_top = no_records = asked = 0
    misses = []
    for concept, questions in ASKS.items():
        for q in questions:
            events = _ask(client, q)
            meta = events["meta"][-1]
            asked += 1
            cited = [r.get("note_id") for r in ((events.get("grounding") or [{}])[-1].get("sentences") or [])]
            if cited and cited[0] == by_concept[concept]:
                first_top += 1
            else:
                misses.append((q, cited[:2]))
            if not meta.get("raw_results"):
                no_records += 1
    return {"first_is_top": first_top, "no_records": no_records, "asked": asked, "misses": misses}


def test_the_meaning_battery_numbers(client, notebook):
    got = measure(client, notebook)
    #: Before (word BM25 only in `_score`, the notes a question's words miss never embedded): 11 of 24 led by the
    #: top meaning match, 13 of 24 with no records. After: 24 and 0.
    assert got["asked"] == 24
    assert got["first_is_top"] == 24, got["misses"]
    assert got["no_records"] == 0
