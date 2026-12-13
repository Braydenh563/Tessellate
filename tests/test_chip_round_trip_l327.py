"""L-chat-327: a chip is offered only when sending its text returns what it promises; a reminder is never set in a past year.

Fixed clock: Sunday 6 December 2026, 10:00.
"""

from __future__ import annotations

import re
from datetime import datetime

from tessellate.ai import composer_chips, follow_dates
from tessellate.ai.composer_chips import WEEK_CHIP

NOW = datetime(2026, 12, 6, 10, 0)


def _history(day: str, answer: str) -> list[dict]:
    return [{"question": "when is the dentist", "answer": answer, "frame": {"dates": [day]}}]


def test_the_day_before_a_coming_day_keeps_its_year():
    said, ask = follow_dates.read("remind me the day before", _history("2026-12-24", "The dentist is on 24 December."), NOW, None)
    assert said is None and "23 December" in (ask or "") and "2027" not in (ask or ""), (said, ask)


def test_the_day_before_a_past_day_is_not_a_reminder_in_a_later_year():
    said, ask = follow_dates.read("remind me the day before", _history("2026-11-24", "The dentist was on 24 November."), NOW, None)
    assert said is None and ask and "2027" not in ask and "already come" in ask, (said, ask)


def test_no_reminder_chip_for_a_past_day_or_today():
    for day in ("2026-11-24", "2026-12-06"):
        chips = composer_chips._day_chips({"dates": [day]}, "", "2026-12-06")  # noqa: SLF001
        assert chips == [], (day, chips)


# The round trip: every chip sent back with the turn's frame returns what it promises (audit 2026-12-06, #11).

import pytest  # noqa: E402

import tests._seed_composer_1110 as seed  # noqa: E402
from tests.test_composer_chips_1110 import _ask, _fixed_now, _then  # noqa: E402, F401

ASKS = [
    "when is my dentist appointment", "when is the exam", "when are the flights",
    "what did I write on 6 November", "what is Anna's birthday",
]


def test_a_past_day_in_the_answer_keeps_this_year_in_the_frame(client, session):
    seed.seed(session)
    frame = _ask(client, "what did I write on 6 November")["frame"]
    assert "2026-11-06" in frame["dates"] and "2027-11-06" not in frame["dates"], frame


@pytest.mark.parametrize("ask", ASKS)
def test_every_chip_returns_what_it_promises(client, session, ask):
    seed.seed(session)
    got = _ask(client, ask)
    for chip in got["chips"]:
        said = _ask(client, chip, _then([], ask, got))["text"]
        assert not re.search(r"\b2027\b.*What should the reminder say|Nothing in your between|general knowledge|When do you want the reminder about (?:the )?(?:day|week)\b", said), (ask, chip, said)
        if chip == WEEK_CHIP:
            assert "dated" in said or "due" in said or "is clear" in said, (ask, chip, said)
        if chip.startswith("Remind me about "):
            assert "remind you on" in said.lower() or "When do you want" in said, (ask, chip, said)


# The contract widened over the fixture notebook: window asks, day asks, the frame's window and the chip that repeats the ask.

WIDE_ASKS = ["what did I write this week", "what did I write last week", "what did I write yesterday", "what did I write on 6 November", "what is due soon"]


@pytest.mark.parametrize("ask", WIDE_ASKS)
def test_no_chip_repeats_the_ask_and_none_says_nothing_dated_for_a_coming_week(client, session, ask):
    seed.seed(session)
    got = _ask(client, ask)
    for chip in got["chips"]:
        assert composer_chips.norm(chip) != composer_chips.norm(ask), (ask, chip)
        said = _ask(client, chip, _then([], ask, got))["text"]
        coming = [d for d in (got.get("frame") or {}).get("dates") or [] if d > "2026-11-10"]
        if chip == WEEK_CHIP and coming:
            assert "Nothing is dated" not in said and "nothing dated" not in said, (ask, chip, coming, said)


def test_the_frame_carries_the_window_the_ask_named(client, session):
    seed.seed(session)
    frame = _ask(client, "what did I write on 6 November")["frame"]
    assert frame["window"] == ["2026-11-06", "2026-11-06"], frame
    assert frame["subject"], frame


def test_that_week_after_two_dates_reads_the_coming_one(client, session):
    seed.seed(session)
    got = _ask(client, "what did I write yesterday")
    assert any(d > "2026-11-10" for d in got["frame"]["dates"]), got["frame"]
    said = _ask(client, WEEK_CHIP, _then([], "what did I write yesterday", got))["text"]
    assert "Nothing is dated" not in said and "12 Nov" in said or "12 November" in said, said
