"""Composer follow-ups to the 2026-12-12 audit (LEDGER L-chat-562): a
pronoun slot question on the next turn ("where does he climb", "is he
moving") read "he" as the whole subject span ("where does Jonas climb
climb") and gave the whole line; a bare "how heavy" after "how heavy is my
squat" was "How heavy is heavy is my squat?" and skipped the digest; and "how
do my two voice memo ideas differ" answered the Guide's Answer style topic on
the word "voice". Each answer is read aloud in its assertion. The second turn
carries the first turn's frame, as the page sends it. Fixed clock."""

from __future__ import annotations

import pytest

from tests._clock import pin_clock
from tests._seed_composer_1212 import NOW, seed
from tests.test_chat_quiz_route_l283 import _chat


def _two_turns(client, first: str, second: str) -> str:
    events = _chat(client, first)
    frame = (events.get("frame") or [{}])[0].get("frame")
    turn = {"question": first, "answer": events["text"], **({"frame": frame} if frame else {})}
    return _chat(client, second, [turn])["text"]


@pytest.mark.parametrize(("first", "second", "answer", "not_said"), [
    #: Read aloud: "Jonas climbs at the Northside gym on Thursdays."
    ("where does Jonas climb", "where does he climb", "Jonas climbs at the Northside gym on Thursdays.", "logistics"),
    #: Read aloud: "Yes, Jonas is moving to Berlin in June."
    ("is Jonas moving", "is he moving", "Yes, Jonas is moving to Berlin in June.", "Northside"),
    #: Read aloud: "Your squat is 80kg."
    ("how heavy is my squat", "how heavy", "Your squat is 80kg.", "bench"),
])
def test_a_follow_on_slot_keeps_its_subject(client, session, monkeypatch, first, second, answer, not_said):
    pin_clock(monkeypatch, NOW)
    seed(session)
    said = _two_turns(client, first, second)
    assert said.startswith(answer), (second, said)
    assert not_said not in said, (second, said)


def test_two_voice_memo_ideas_are_compared_from_the_notes(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    seed(session)
    said = _chat(client, "how do my two voice memo ideas differ")["text"]
    #: Read aloud: "Your two voice memo ideas, side by side:" then the podcast and the newsletter.
    assert said.startswith("Your two voice memo ideas, side by side:"), said
    assert "podcast" in said and "newsletter" in said, said
    assert "Guide" not in said and "It used to be" not in said, said
