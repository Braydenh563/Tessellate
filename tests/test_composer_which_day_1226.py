"""Which of two days comes first is the app's to work out, a model running or not: a 1.5B model said 14 March is earlier
than 19 February (real inference, 2026-12-26)."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import composer_digest, composer_extra
from tessellate.ai.composer_study import Ctx
from tests._clock import pin_clock
from tests.test_chat_general_1226 import _events, _said

NOW = datetime(2026, 12, 26, 9, 0)
NOTES = [
    {"id": 1, "content": "Car: the garage quoted 340 pounds for the clutch by 3 January. MOT runs out on 14 March", "created_at": "2026-12-20"},
    {"id": 2, "content": "Mum: birthday 19 February, wants the blue scarf", "created_at": "2026-12-20"},
    {"id": 3, "content": "Work: quarterly review with Tomasz on 9 January at 10am, slides due the Monday before", "created_at": "2026-12-20"},
    {"id": 4, "content": "Holiday idea: ferry to Santander, ten days in June", "created_at": "2026-12-20"},
]
ASKED = [
    ("is my mot due before mum's birthday?", "No, mum's birthday comes first: 19 February 2027, 23 days before the MOT on 14 March 2027"),
    ("is mum's birthday before the mot", "Yes, mum's birthday is on 19 February 2027, 23 days before the MOT on 14 March 2027"),
    ("does my MOT run out after mum\u2019s birthday?", "Yes, the MOT runs out on 14 March 2027, 23 days after mum's birthday on 19 February 2027"),
    ("which comes first, the work review or the mot?", "The work review comes first: 9 January 2027, 64 days before the MOT on 14 March 2027"),
    ("the mot or mum's birthday, which is sooner", "Mum's birthday comes first: 19 February 2027, 23 days before the MOT on 14 March 2027"),
    ("how many days between mum's birthday and the mot", "23 days, from mum's birthday on 19 February 2027 to the MOT on 14 March 2027"),
]


@pytest.mark.parametrize(("question", "line"), ASKED)
def test_the_app_sets_the_two_days_against_each_other(question, line):
    assert composer_extra.asks_worked(question)
    reply = composer_extra.worked(Ctx(question=question, notes=NOTES, now=NOW))
    assert reply is not None and reply.text.startswith(line + ", from [")
    assert len(reply.cites) == 2
    assert composer_digest.answer(question, NOTES, today=NOW.date())["text"].startswith(line)


@pytest.mark.parametrize("question", [
    "is the holiday before the mot",  # a month is not a day
    "is the dentist before the mot", "how long between the trains and the bus", "did I feed the cat before work", "what comes first",
])
def test_nothing_is_said_when_a_note_does_not_date_both(question):
    assert composer_extra.worked(Ctx(question=question, notes=NOTES, now=NOW)) is None


def test_it_is_answered_with_a_model_running(ai_client, fake_ollama, monkeypatch):
    pin_clock(monkeypatch, NOW)
    for note in NOTES:
        ai_client.post("/entries", json={"content": note["content"]})
    said = _said(_events(ai_client, "is my mot due before mum's birthday?", use_tools=True))
    assert said.startswith("No, mum's birthday comes first: 19 February 2027")
