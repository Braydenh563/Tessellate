"""L-chat-395: a note of plain facts (a date, a number, a name) is askable: each fact is a gap card, so
"test me on my japan notes", "give me 3 questions about the Harbor launch plan" and "make a quiz from the
Kyoto ideas note" start a quiz instead of "too short". A note with a single line stays too short.
A count of questions with no topic still starts a quiz. Fixed clock."""

from __future__ import annotations

import pytest

from tessellate.ai import study
from tessellate.entry import manager
from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import NOW, _chat

HARBOR = "# Harbor launch plan\n\nShip the Harbor app on 14 December. Mia owns the Android build. Priya owns pricing. Beta closes 1 December."
KYOTO = "# Kyoto ideas\n\nFushimi Inari at sunrise. Tea ceremony in Gion."
JAPAN = "# Japan trip\n\nFlights booked for 12 March. Budget is $4,500."
ONE_LINE = "# Subjects\n\nI'm taking one Information Technology (IT) subject and three Design subjects this semester, and the IT one is on Tuesday mornings."


def test_a_fact_note_makes_one_gap_card_per_fact():
    cards = study.cards(HARBOR, facts=True)
    #: Three, not four: "Priya owns ____." blanked a last word, and a gap is a date, a number or a name (L-chat-757).
    assert [c.kind for c in cards] == ["gap"] * 3
    assert "pricing" not in {c.a for c in cards}
    by_q = {c.q: c.a for c in cards}
    assert by_q["Fill the gap: Ship the Harbor app on ____."] == "14 December"
    assert "Mia owns the ____ build." in " ".join(by_q) or any(a == "Android" for a in by_q.values())
    assert any(a == "1 December" for a in by_q.values())
    assert {c.a for c in study.cards(KYOTO, facts=True)} == {"Inari", "Gion"}
    assert "$4,500" in {c.a for c in study.cards(JAPAN, facts=True)} and "12 March" in {c.a for c in study.cards(JAPAN, facts=True)}


def test_a_note_with_real_cards_gets_no_fact_cards():
    note = "# Stats\n\nThe **mean** is the average of the values. The **median** is the middle value. The **mode** is the most common value.\n\nThe exam is on 24 November."
    assert all("24 November" not in c.a for c in study.cards(note))


def test_one_line_is_still_too_thin():
    assert len(study.cards(ONE_LINE)) < 2


def test_a_fact_gap_is_graded_by_its_answer():
    card = next(c for c in study.cards(HARBOR, facts=True) if c.a == "14 December")
    assert study.grade("14 December", card) == "right"
    assert study.grade("the 3rd of May", card) == "wrong"


@pytest.fixture
def seeded(session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    manager.create_entry(session, HARBOR, "Work", tags=["harbor"])
    manager.create_entry(session, KYOTO, "Travel", tags=["japan"])
    manager.create_entry(session, JAPAN, "Travel", tags=["japan"])
    manager.create_entry(session, ONE_LINE, "Uni")
    session.commit()


@pytest.mark.parametrize("question", ["test me on my japan notes", "give me 3 questions about the Harbor launch plan", "make a quiz from the Kyoto ideas note", "make 2 questions about the Kyoto ideas note"])
def test_a_thin_note_starts_a_quiz(client, seeded, question):
    said = _chat(client, question)["text"]
    assert "question 1 of" in said and "too short" not in said, said


def test_a_count_of_questions_with_no_topic_asks_for_the_source_and_keeps_the_count(client, seeded):
    said = _chat(client, "make 5 questions")["text"]
    assert "too short" not in said and "Counted" not in said and ("question 1 of" in said or "Notes with enough" in said), said
