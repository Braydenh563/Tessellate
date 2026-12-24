"""An answer keeps the note's own words when a rewrite is not certain (audit 1222).

"Serviced 4 October by Dave" was said back as "You serviced 4 October by Dave", a plan spelled like a past ("Cut
back the lavender") as done, and a rule that holds "today" as over on the day it was written. A plain quote beats
a wrong sentence. Fixed clock.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta

import pytest

from tessellate.ai import composer_digest_sentences, composer_digest_tense, composer_subject, realise
from tessellate.entry import manager
from tests._clock import pin_clock

NOW = datetime(2026, 12, 20, 12, 0)


@pytest.fixture
def ask(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)

    def go(notes: list, question: str) -> str:
        for content, days in notes:
            at = NOW - timedelta(days=days)
            entry = manager.create_entry(session, content, dates=False, commit=False)
            entry.created_at = at
            manager.record_dates(session, entry, now=at)
        session.commit()
        text = ""
        body = {"question": question, "answer_from": "notes", "notes_only": True, "use_tools": False}
        with client.stream("POST", "/chat/stream", json=body) as response:
            for line in response.iter_lines():
                if line.strip() and (event := json.loads(line))["type"] == "answer":
                    text += event["delta"]
        return text

    return go


@pytest.mark.parametrize("line", [
    "Taught by Dr. Okafor on Tuesdays", "Woven by hand in 1890", "Repaired last week by the garage", "Closed on Sundays",
    "Blocked on the vendor's reply", "Serviced 4 October 2026 by Dave, £90", "Founded in 1974 by two sisters", "Held in the main hall",
    "Cancelled, too expensive", "Cut back the roses after the frost", "Put the bins out on Thursday", "Smoked paprika in the top drawer",
    "Left knee hurts", "Kept in the shed", "Checked by Mina",
])
def test_a_line_that_may_not_be_the_writers_act_is_kept(line):
    assert composer_subject.give_subject(line) == line
    assert not composer_digest_tense._wrote(line, 0).startswith(("you " + line[:4].lower(), "you " + line.split()[0].lower()))  # noqa: SLF001


@pytest.mark.parametrize(("line", "said"), [
    ("Walked by the river", "You walked by the river"), ("Worked on the talk until 9", "You worked on the talk until 9"),
    ("Went by train to York", "You went by train to York"), ("Repaired the fence last week", "You repaired the fence last week"),
    ("Picked up the parcel", "You picked up the parcel"), ("Baked 12 muffins", "You baked 12 muffins"),
    ("Sent Dana the slides on Friday", "You sent Dana the slides on Friday"), ("Slept badly", "You slept badly"),
])
def test_what_the_writer_did_still_gets_its_subject(line, said):
    assert composer_subject.give_subject(line) == said


@pytest.mark.parametrize(("text", "said"), [
    ("The retention rule is ninety days today, which is too long", "The retention rule is ninety days as of 4 November, which is too long"),
    ("Note what tomorrow needs before bed", "Note what tomorrow needs before bed"),
    ("Keep the Thursday run slow until it is easy", "Keep the Thursday run slow until it is easy"),
    ("The parcel came today", "The parcel came on 4 November"),
])
def test_only_a_dated_event_is_pinned(text, said):
    written, now = date(2026, 11, 4), date(2026, 11, 20)
    told = composer_digest_sentences._TODAY.set(now)  # noqa: SLF001
    try:
        pinned = composer_digest_sentences._pin(text, written)  # noqa: SLF001
    finally:
        composer_digest_sentences._TODAY.reset(told)  # noqa: SLF001
    if "parcel" in text:
        assert "4 November" in pinned and "today" not in pinned
    else:
        assert pinned == said
    assert realise.pin_deictic(text, written, now) == said


@pytest.mark.parametrize(("note", "question", "want"), [
    ("# Piano\n\nTuned 3 June 2026 by Mrs. Adeyemi, £70", "who tuned the piano?", "Mrs. Adeyemi"),
    ("# Allotment jobs\n\nCut back the brambles after the frost. Put netting over the kale.", "what is the allotment plan", "Cut back the brambles after the frost"),
    ("# Sync rules\n\nThe merge rule is newest-first today, which loses edits.", "what is the merge rule", "is newest-first as of"),
    ("# Eye clinic\n\nConsultant: Dr. Farah Aziz, room 4.", "who is my consultant at the eye clinic", "Dr. Farah Aziz"),
    ("# Intervals\n\nSlow the Tuesday run down until it is boring.", "what is my intervals plan", "the Tuesday run down until it is boring"),
])
def test_the_answer_keeps_the_notes_words(ask, note, question, want):
    said = ask([(note, 30), ("# Bread\n\nProve overnight in the fridge.", 3)], question)
    assert want in said, said
    assert not any(bad in said for bad in ("You tuned", "You cut", "you cut", "You put", "was newest", "was boring")), said
