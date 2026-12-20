"""L-chat-733: the answer to a question the composer just asked fills its slot and is never searched. Each answer is read
aloud in the assertion. Fixed clock."""

from __future__ import annotations

import pytest

from tessellate.ai import composer_suggest
from tests._clock import pin_clock
from tests._seed_acts_735 import NOW, seed, turns


@pytest.mark.parametrize(("first", "reply", "starts"), [
    #: Read aloud: "Once you confirm, I will make a new note: “Bought new golf shoes for 120 dollars”."
    ("new note", "Bought new golf shoes for 120 dollars", "Once you confirm, I will make a new note: “Bought new golf shoes for 120 dollars”"),
    #: Read aloud: "I can remind you on Friday at 9am: call mum. Confirm to go ahead, or Cancel."
    ("remind me", "call mum on friday at 9", "I can remind you on Friday at 9am: call mum."),
    #: Read aloud: "Shall I rename the note “Gym routine ...” to “Strength plan”? Confirm or Cancel."
    ("rename a note", "gym note to Strength plan", "Shall I rename the note “Gym routine"),
])
def test_the_reply_fills_the_slot(client, session, monkeypatch, first, reply, starts):
    pin_clock(monkeypatch, NOW)
    seed(session)
    said = turns(client, first, reply)[1]["text"]
    assert said.startswith(starts), (reply, said)
    assert "do not mention" not in said, said


def test_a_question_is_not_the_slots_answer(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    seed(session)
    #: Read aloud: "Your handicap is 24."
    assert turns(client, "new note", "what is my handicap")[1]["text"].startswith("Your handicap is 24"), "a new ask is answered"


def test_only_a_waiting_question_has_a_slot():
    history = [{"question": "new note", "answer": "Something else entirely."}]
    assert composer_suggest.fill_detail("Bought shoes", history) is None
    assert composer_suggest.fill_detail("Bought shoes", []) is None
