"""The promises asked for in words, in Ask and Chat, with no model."""

from __future__ import annotations

from datetime import timedelta

import pytest

from tessellate.ai import parity_reads, promises_ask
from tessellate.core.database import Entry
from tests._clock import SUITE_NOW, pin_clock


@pytest.fixture(autouse=True)
def _notebook(monkeypatch, session):
    pin_clock(monkeypatch, SUITE_NOW)
    for days, content in (
        (40, "Borrowed Dan's drill for the shelves."),
        (31, "I told Lena I'd send her two case studies."),
        (20, "I promised Priya a written scope."),
        (17, "Sent Priya the scope."),
        (12, "Tom will approve the second invoice."),
        (9, "Lent Marcus the lamp."),
        (1, "Lena rang about dates\nAsked for the case studies again."),
    ):
        session.add(Entry(content=content, created_at=SUITE_NOW - timedelta(days=days)))
    session.commit()


@pytest.mark.parametrize("asked", ["What do I owe people?", "what have I promised", "who's waiting on me?", "what promises have I made?"])
def test_what_i_owe(session, asked):
    said = promises_ask.answer(session, asked)
    assert said.startswith("You owe two people two things:")
    assert "**Lena**: send two case studies, from 1 July, up again on 31 July ([Lena rang about dates](#/notes/7))" in said
    assert "**Dan**: give back the drill" in said
    assert "Tom" not in said


@pytest.mark.parametrize("asked", ["what am I waiting on?", "Who am I waiting for", "who owes me something", "what do people owe me?"])
def test_what_i_am_owed(session, asked):
    said = promises_ask.answer(session, asked)
    assert said.startswith("You are waiting on two people for two things:")
    assert "**Tom**: approve the second invoice" in said


@pytest.mark.parametrize("asked", ["what did I promise Lena?", "what's outstanding with Lena", "what is Lena waiting on me for?", "what did I say I'd do for Lena?"])
def test_one_person(session, asked):
    assert promises_ask.answer(session, asked).startswith("You owe Lena one thing:\n\n- Send two case studies")


def test_somebody_you_are_square_with_is_told_with_the_sentence_that_says_so(session):
    said = promises_ask.answer(session, "what do I owe Priya?")
    assert said.startswith("Your notes show nothing open that you owe Priya. The last thing was to send a written scope, settled on 15 July")


def test_only_the_things_to_hand_back(session):
    assert promises_ask.answer(session, "what have I borrowed?").startswith("You have one thing to give back:\n\n- **Dan**")
    assert promises_ask.answer(session, "what have I lent out?").startswith("One person has one thing of yours:\n\n- **Marcus**")


@pytest.mark.parametrize(
    ("asked", "starts"),
    [
        ("did I ever send Lena the case studies?", "Not yet, from what your notes say. The last word on it is from 31 July: “Asked for the case studies again.”"),
        ("Did I send Priya the scope?", "Yes, on 15 July: “Sent Priya the scope.”"),
        ("has Tom approved the second invoice yet?", "Not yet, from what your notes say. The last word on it is from 20 July"),
        ("have I sent the two case studies yet", "Not yet, from what your notes say."),
    ],
)
def test_whether_it_happened(session, asked, starts):
    assert promises_ask.answer(session, asked).startswith(starts)


@pytest.mark.parametrize(
    "asked",
    [
        "what do I owe the council?",  # nobody the promises know: the notes' own readers go on
        "did I finish the report",
        "who is Tom",
        "what did Tom say about the invoice",
        "promises",  # a word to search for
        "what are you waiting for",
        "did I water the plants",
        "",
    ],
)
def test_not_a_question_for_the_promises(session, asked):
    assert promises_ask.answer(session, asked) is None


@pytest.mark.parametrize(
    ("note", "asked"),
    [
        ("I'll send Tom the gas invoice.\nSent Tom the gas invoice.", "did I pay the gas invoice"),
        ("Tom will send the water invoice.\nTom sent the water invoice.", "did Tom cancel the water invoice"),
        ("I'll write the launch email for Priya.\nSent Priya the launch email.", "did I delete the launch email"),
        ("I'll send Tom the gas invoice.", "have I paid the gas invoice yet"),
        ("Still waiting on Tom for the SMS budget.\nTom approved the SMS budget.", "did Tom send the SMS budget"),
        ("I'll review the brand deck for Priya.", "did I send Priya the brand deck"),
    ],
)
def test_another_deed_is_not_answered(session, note, asked):
    session.add(Entry(content=note, created_at=SUITE_NOW - timedelta(days=1)))
    session.commit()
    assert promises_ask.answer(session, asked) is None


@pytest.mark.parametrize("asked", ["did I send Priya the launch email", "did I write the launch email", "did I email Priya the launch email"])
def test_the_same_deed_is_answered_in_its_other_words(session, asked):
    session.add(Entry(content="I'll write the launch email for Priya.\nSent Priya the launch email.", created_at=SUITE_NOW - timedelta(days=1)))
    session.commit()
    assert promises_ask.answer(session, asked).startswith("Yes, on 31 July: “Sent Priya the launch email.”")


def test_nothing_open_is_said(session):
    session.query(Entry).delete()
    session.commit()
    assert promises_ask.answer(session, "what do I owe people") == "Your notes show nothing open that you owe anyone."
    assert "yours or anyone else's" in promises_ask.answer(session, "show my promises")


def test_both_paths_read_them(client, session):
    """With a model up the same words are handed to it as facts; with none they are the answer."""
    words = promises_ask.answer(session, "what do I owe people?")
    assert parity_reads.answer(session, "what do I owe people?", model=True) == words
    said = client.post("/chat", json={"question": "what do I owe people?"}).json()["ai_response"]
    assert words in said
