"""L-chat-1906: the sentence readers over a notebook other than the 200-question set's, so they are not fitted to it."""

from __future__ import annotations

import pytest

from tests import _ask_set
from tests._clock import pin_clock

NOTES = [
    "# Book club\n\nBook club meets in room A4 on Mondays. My book club is Ana and Raj.",
    "# Placement\n\nTeaching placement at Northfield starts on 3 March. The staffroom is at 12 Hill Street.",
    "# Rex\n\nRex's check-up is due on 4 April at Town Vets. Rex is my dog.",
    "# Aunt Jo\n\nAunt Jo's birthday is on 2 May. She likes gardening. She wants a copper watering can.",
    "# Raj\n\nRaj is my flatmate. Ask Raj before using the van. Raj asked me to water the plants.",
    "# Audit\n\nFire audit is on 8 February at 9am. Clear the corridor first.",
    "# Trip to Oslo\n\nFlying to Oslo on 9 June with Ana. Fares cost 900 return with Norse. Staying at the Harbour Lodge for 4 nights.",
    "# BIO200 exam\n\nBIO200 final exam is on 20 June in the gym.",
    "# Office\n\nThe office wifi password is teapot9.",
    "# Safe\n\nThe safe code is 7788.",
    "# Swim\n\nSwam 1 km in 24 minutes on 3 December. Swam 1 km in 22 minutes on 9 December.",
    "# Run\n\nRan 5k in 25 minutes on 2 December. Ran 10 km in 48 minutes on 8 December.",
]


@pytest.fixture
def ask(client, session, monkeypatch):
    from tessellate.entry import manager

    pin_clock(monkeypatch, _ask_set.NOW)
    for note in NOTES:
        manager.create_entry(session, note)
    session.commit()

    def asked(question: str, history: list[dict] | None = None) -> dict:
        return _ask_set._ask(client, question, history or [])

    return asked


@pytest.mark.parametrize("question, want", [
    ("where does my book club meet", "A4"),
    ("where is my placement", "Northfield"),
    ("who is rex", "dog"),
    ("what does aunt jo want for her birthday", "copper watering can"),
    ("what did raj ask me to do", "water the plants"),
    ("what should I do before the audit", "corridor"),
    ("which airline am I flying", "Norse"),
    ("which exam is in june", "BIO200"),
    ("which was my faster swim", "22"),
    ("which was my faster run", "48"),  # the better pace, over twice the distance
    ("which was my slower run", "25 minutes"),
])
def test_the_lead_answers(ask, question, want):
    text = ask(question)["text"]
    assert want.lower() in _ask_set.lead(text).lower(), text


@pytest.mark.parametrize("question", ["what is the office door code", "how much does raj earn", "when is the chem300 final"])
def test_a_fact_no_note_holds_is_said_so(ask, question):
    text = ask(question)["text"]
    assert _ask_set.right({"want": ["!none"], "avoid": []}, text), text


@pytest.mark.parametrize("question", ["what is the safe code", "what is the office wifi password", "when is the bio200 final"])
def test_a_fact_a_note_holds_is_not_refused(ask, question):
    assert "nothing in your notes" not in ask(question)["text"].lower()


@pytest.mark.parametrize("first, then, want", [
    ("when am I flying to oslo", "how much will it cost", "900"),
    ("where am I staying", "for how long", "4 nights"),
])
def test_follow_ups(ask, first, then, want):
    got = ask(first)
    text = ask(then, [{"question": first, "answer": got["text"], **({"frame": got["frame"]} if got["frame"] else {})}])["text"]
    assert want in _ask_set.lead(text), text


def test_a_possessive_question_does_not_fail_the_digest(ask, caplog):
    ask("when is rex's check-up")
    assert "the digest failed" not in caplog.text
