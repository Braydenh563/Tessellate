"""Everyday words that missed their note, from a blind tester with no model running (L-chat-8402): "reference number"
for "ref", "electricity" for "electric", a bills ask that told one bill, and a price or a day of theirs answered by the
encyclopedia."""

from __future__ import annotations

import json

import pytest

NOTES = [
    "Biscuit's booster is due at the vet on 14 January, bring the vaccination card.",
    "# Holiday\n\nHotel Miramar in Lisbon. Booking ref HX4471. Check in from 3pm.",
    "Electric is £82 a month with Octopus, up from £74.",
    "Water bill £31, due 9 January.",
    "Council tax £142 goes out on the 1st.",
    "Broadband £29 a month, contract ends in March.",
    "Lunch with Sam was £18.",
    "The boiler was serviced on 3 November by Dave Lunt, 07700 900123.",
    "GP appointment 8 January at 9:20, ask about knee.",
]


@pytest.fixture
def ask(client):
    for note in NOTES:
        saved = client.post("/entries", json={"content": note})
        assert saved.status_code < 300

    def run(question: str) -> str:
        with client.stream("POST", "/chat/stream", json={"question": question}) as response:
            events = [json.loads(line) for line in response.iter_lines() if line.strip()]
        return "".join(e.get("delta", "") for e in events if e["type"] == "answer")

    return run


@pytest.mark.parametrize(("question", "says"), [
    ("when are the dog's jabs", "14 January"),
    ("what's the reference number for the hotel", "HX4471"),
    ("what's the booking reference", "HX4471"),
    ("how much is the electricity", "£82"),
    ("how much do I pay for power", "£82"),
    ("how much do we spend on electricity", "£82"),
    ("how much is the wifi", "£29"),
    ("how much does the internet cost", "£29"),
    ("what should I take to the vet", "vaccination card"),
    ("what should I bring to the vet", "vaccination card"),
    ("when do I see the doctor", "8 January"),
    ("when am I going to the vet", "14 January"),
])
def test_another_word_for_it_finds_the_note(ask, question, says):
    assert says in ask(question).split("\n")[0]


@pytest.mark.parametrize("question", ["what bills do I have", "which bills do I pay", "list my bills", "what are my outgoings"])
def test_every_bill_is_told(ask, question):
    said = ask(question)
    assert all(price in said for price in ("£82", "£31", "£142", "£29")), said
    assert "£18" not in said, said


def test_a_bill_written_twice_is_one_bill(ask, client):
    client.post("/entries", json={"content": NOTES[3]})
    assert ask("what bills do I have").count("Water bill") == 1


def test_a_price_is_never_an_explanation(client):
    """With no note of it: "how much is the electricity" was told what a current is."""
    with client.stream("POST", "/chat/stream", json={"question": "how much is the electricity"}) as response:
        said = "".join(json.loads(line).get("delta", "") for line in response.iter_lines() if line.strip())
    assert "electric charge" not in said and said


def test_a_day_is_told_once(ask):
    said = ask("what's on in the next month")
    assert "due 9 January" in said and "due 9 January due" not in said, said


def test_find_me_searches_for_the_thing(ask):
    said = ask("find me the electric bill")
    assert "me the electric" not in said and "£82" in said, said


@pytest.mark.parametrize("question", ["show me the vet note", "show me the thing"])
def test_a_note_asked_for_is_never_general_knowledge(ask, question):
    said = ask(question)
    assert "General knowledge" not in said and "jigsaw" not in said.lower(), said
    assert "vet" not in question or "booster" in said, said
