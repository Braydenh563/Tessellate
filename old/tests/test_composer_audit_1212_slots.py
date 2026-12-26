"""Composer audit 2026-12-12 row 14 (L-chat-483): a slot question was
answered with the whole cited line. "how much can I squat" gave all three
lifts, "how many nights in Kyoto" the whole trip, "who wrote Deep Work" the
book's line twice, "is Jonas moving" and "am I free on 18 December" no yes or
no, and "how many nights in total in Japan" no total.

The asked slot (how much, how many, where, who, yes or no) now picks its span
from the cited sentence, and a yes or no question opens with Yes or No. Each
answer is read aloud in the assertion. Fixed clock."""

from __future__ import annotations

import pytest

from tests._clock import pin_clock
from tests._seed_composer_1212 import NOW, seed
from tests.test_chat_quiz_route_l283 import _chat


@pytest.mark.parametrize(("question", "answer", "not_said"), [
    #: Read aloud: "You can squat 80kg."
    ("how much can I squat", "You can squat 80kg.", "bench"),
    #: Read aloud: "Your squat is 80kg."
    ("how heavy is my squat", "Your squat is 80kg.", "bench"),
    #: Read aloud: "You have 3 nights in Kyoto."
    ("how many nights in Kyoto", "You have 3 nights in Kyoto.", "Osaka"),
    #: Read aloud: "You have 9 nights in total: Tokyo 4, Kyoto 3 and Osaka 2."
    ("how many nights in total in Japan", "You have 9 nights in total: Tokyo 4, Kyoto 3 and Osaka 2.", "Flights"),
    #: Read aloud: "Jonas climbs at the Northside gym on Thursdays."
    ("where does Jonas climb", "Jonas climbs at the Northside gym on Thursdays.", "logistics"),
    #: Read aloud: "Cal Newport wrote Deep Work."
    ("who wrote Deep Work", "Cal Newport wrote Deep Work.", "schedule every minute"),
    #: Read aloud: "Yes, Jonas is moving to Berlin in June."
    ("is Jonas moving", "Yes, Jonas is moving to Berlin in June.", "Northside"),
])
def test_the_slot_is_the_answer(client, session, monkeypatch, question, answer, not_said):
    pin_clock(monkeypatch, NOW)
    seed(session)
    said = _chat(client, question)["text"]
    assert said.startswith(answer), (question, said)
    assert not_said not in said, (question, said)


def test_a_busy_day_is_not_free(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    seed(session)
    said = _chat(client, "am I free on 18 December")["text"]
    #: Read aloud: "No. One dated item for Friday 18 December:" then the dentist line.
    assert said.startswith("No. "), said
    assert "Dentist filling" in said, said


def test_an_empty_day_is_free(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    seed(session)
    said = _chat(client, "am I free on 16 December")["text"]
    #: Read aloud: "Yes, nothing is dated Wednesday 16 December, so you look free."
    assert said.startswith("Yes, nothing is dated Wednesday 16 December"), said
