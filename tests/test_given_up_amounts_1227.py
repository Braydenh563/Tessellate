"""What is paid now, and for what (hub review of the money answers, 2026-12-27): "Cancelled Disney, 7.99 a month." was
added to what is paid, and "how much do I pay for the gym" gave the first price of the line, Netflix's."""

from __future__ import annotations

import subprocess
import sys
from datetime import timedelta

import pytest

from tessellate.ai import standing_amounts
from tessellate.entry import manager
from tests._clock import SUITE_LOCAL, pin_clock
from tests.test_chat_no_wrong_answer_1226 import _said
from tests.test_chat_quiz_route_l283 import _chat

LIST = "Netflix is 10.99 a month, Spotify 11.99, gym 32"
ASKED = ("how much do I spend on subscriptions a month", "what subscriptions do I pay for")

GIVEN_UP = [
    ". Cancelled Disney 7.99.", ". Cancelled Disney, 7.99 a month.", ". Canceled Disney: 7.99 a month", ". Stopped Disney, 7.99 a month.",
    ". Dropped Disney, 7.99 a month.", ". Got rid of Disney, 7.99 a month.", ". Gave up Disney, 7.99 a month", ". Disney, 7.99 a month, cancelled.",
    ". Disney 7.99 a month, dropped it in May.", ". Disney 7.99 a month, got rid of it.", ". Disney 7.99 a month but stopped it.",
    ". Disney was 7.99 a month until I cancelled it.", ". Cancelled Disney in May, it was 7.99 a month.", ". Cancelled Disney, too dear, it was 7.99 a month.",
    ". No longer have Disney, 7.99 a month.", ". Cancelled Disney and Hulu, 7.99 a month.",
    ", Disney 7.99 (cancelled)", ", Disney 7.99, cancelled", ", Disney 7.99, got rid of it", ", cancelled Disney 7.99", ", dropped Disney 7.99",
]
STILL_PAID = [
    ". Nearly cancelled Disney, 7.99 a month.", ". Almost dropped Disney, 7.99 a month.", ". Cancelled Disney, then took it back, 7.99 a month.",
    ". Disney 7.99 a month, nearly cancelled it.", ". Disney 7.99 a month, cancelled it, then signed up again.", ". Need to cancel Disney, 7.99 a month.",
    ". Haven't cancelled Disney, 7.99 a month.", ". Thinking of getting rid of Disney, 7.99 a month.", ". Disney dropped to 7.99 a month.",
    ". Should have cancelled Disney, 7.99 a month.", ", Disney 7.99, nearly cancelled", ", nearly cancelled Disney 7.99", ", Disney 7.99, cancelled then took it back",
]


@pytest.mark.parametrize("asked", ASKED)
@pytest.mark.parametrize("tail", GIVEN_UP)
def test_what_was_given_up_is_not_paid(asked, tail):
    said = _said(asked, LIST + tail)
    assert "54.98 a month in all" in said and "7.99 a month" not in said, said


@pytest.mark.parametrize("tail", STILL_PAID)
def test_what_was_nearly_given_up_or_taken_back_still_is(tail):
    said = _said(ASKED[0], LIST + tail)
    assert "62.97 a month in all" in said and "Disney 7.99 a month" in said, said


def test_a_list_goes_on_after_what_was_given_up():
    said = _said(ASKED[0], "Netflix is 10.99 a month (cancelled), Spotify 11.99, Disney 7.99, cancelled, gym 32")
    assert "43.99 a month in all" in said and "10.99" not in said and "7.99 a month" not in said, said


@pytest.mark.parametrize("text", [
    LIST, LIST + ". Cancelled Disney 7.99.", "Netflix is 10.99 a month, gym 32", "Netflix 10.99 a month and gym 32",
    "Subscriptions\n\nNetflix is 10.99 a month, gym 32.", "Gym 32 a month, Netflix 10.99",
])
@pytest.mark.parametrize("asked", ["how much do I pay for the gym", "how much is the gym", "how much does the gym cost"])
def test_the_figure_is_the_one_beside_the_thing_asked_about(client, session, text, asked):
    manager.create_entry(session, text)
    session.commit()
    said = _chat(client, asked)["text"]
    assert said.startswith("32 a month:"), said


def test_the_figure_beside_it_with_no_model_reader_either():
    assert "gym 32 a month" in _said("how much do I pay for the gym", "Netflix is 10.99 a month, gym 32")
    assert "10.99" not in _said("how much do I pay for the gym", "Netflix is 10.99 a month. Gym is 32.")


@pytest.mark.parametrize(("asked", "starts"), [("how much do I pay for Disney", "Nothing now:"), ("how much was Disney", "7.99 a month:")])
def test_what_was_given_up_costs_nothing_now(client, session, asked, starts):
    manager.create_entry(session, LIST + ". Cancelled Disney, 7.99 a month.")
    session.commit()
    said = _chat(client, asked)["text"]
    assert said.startswith(starts) and "Cancelled Disney" in said, said


def test_a_thing_with_its_price_further_on_keeps_it(client, session):
    manager.create_entry(session, "Flight 12, booked by Sam, cost 340")
    session.commit()
    assert _chat(client, "how much did the flight cost")["text"].startswith("340")


def _day(ahead: int) -> str:
    day = SUITE_LOCAL.date() + timedelta(days=ahead)
    return f"{day.day} {day:%B %Y}"


def test_a_deadline_says_how_far_off_it_is_and_what_else_names_it(client, session, monkeypatch):
    pin_clock(monkeypatch, SUITE_LOCAL)
    manager.create_entry(session, f"# Kiln build\n\nThe deadline is {_day(44)}")
    manager.create_entry(session, "Kiln deadline worry: the bricks are late")
    manager.create_entry(session, "Oat milk")
    session.commit()
    said = _chat(client, "when is the kiln deadline")["text"]
    assert said.startswith(f"{_day(44)}, in 44 days: "), said
    assert "**Also:**" in said and "bricks are late" in said and "Oat" not in said, said


@pytest.mark.parametrize(("ahead", "says"), [(1, "tomorrow"), (0, "today"), (-3, "3 days ago")])
def test_a_deadline_near_or_past_says_so(client, session, monkeypatch, ahead, says):
    pin_clock(monkeypatch, SUITE_LOCAL)
    manager.create_entry(session, f"# Kiln build\n\nDeadline: {_day(ahead)}")
    session.commit()
    said = _chat(client, "when is the kiln deadline")["text"]
    assert said.startswith(f"{_day(ahead)}, {says}: ") and "Also" not in said, said


@pytest.mark.parametrize("asked", ["tell me about zorblax", "tell me about the zorblax treaty"])
def test_a_word_no_note_has_is_said_to_be_in_none(client, session, asked):
    manager.create_entry(session, "Oat milk and bread")
    session.commit()
    said = _chat(client, asked)["text"]
    assert said.startswith(f"There's nothing in your notes about {asked.removeprefix('tell me about ')}."), said


@pytest.mark.parametrize(("text", "paid"), [
    ("Netflix used to be £8.99 a month, now £10.99 a month", [("Netflix", 10.99)]),
    ("Netflix used to be $8 a month... now it is $12.99 a month", [("Netflix", 12.99)]),
    ("Stopped at the shop, coffee is $4 a day", [("coffee", 4)]),
    ("I quit smoking, gym is $40 a month", [("gym", 40)]),
    ("Quit the gym ($40 a month)", []),
    ("The gym I quit was $40 a month", []),
    ("Rent, $300 a week", [("Rent", 300)]),
    ("Netflix $10.99 a month, Disney $7.99, cancelled the gym", [("Netflix", 10.99), ("Disney", 7.99)]),
    ("Cancelled Disney 7.99, HBO 5.99 a month", [("HBO", 5.99)]),
])
def test_each_amount_is_read_with_its_own_thing(text, paid):
    assert [(a.name, a.value) for a in standing_amounts.read(text) if not a.over] == paid


def test_a_note_that_only_talks_of_a_deadline_does_not_hide_it(client, session, monkeypatch):
    pin_clock(monkeypatch, SUITE_LOCAL)
    manager.create_entry(session, f"Harbor project. Deadline: {_day(44)}. Budget is 40,000 pounds.")
    manager.create_entry(session, "Harbor: ask for the deadline to move")
    session.commit()
    said = _chat(client, "when is the harbor deadline")["text"]
    assert said.startswith(f"{_day(44)}, in 44 days: ") and "ask for the deadline to move" in said, said


@pytest.mark.parametrize(("asked", "text", "price"), [
    ("how much is the gym", "£30 a month for the gym", "30"),  # the amount opens the sentence: this one raised
    ("how much do I pay for the gym", "$30 a month for the gym", "30"),
    ("how much is water", "Water used to be £30 a month, now it is £36", "36"),
    ("how much is the phone bill", "Phone bill used to be £20 a month, now £25", "25"),
    ("how much is water", "Water used to be £30 a month, now it's £36 a month", "36"),
    ("how much is PureGym", "Cancelled my old gym and joined PureGym, £25 a month", "25"),
    ("how much is PureGym", "Cancelled my old gym, then joined PureGym, £25 a month", "25"),
    ("how much is the newspaper", "Newspaper: dropped Saturday delivery, £14 a month", "14"),
])
def test_a_price_that_stands_beside_something_given_up_is_still_said(client, session, asked, text, price):
    manager.create_entry(session, text)
    session.commit()
    for said in (_said(asked, text), _chat(client, asked)["text"]):
        assert price in said and "nothing now" not in said.lower(), said


@pytest.mark.parametrize(("text", "standing"), [
    ("£30 a month for the gym", [("gym", 30.0)]),
    ("Joined PureGym, £25 a month", [("PureGym", 25.0)]),
    ("Water used to be £30 a month, now it is £36", [("Water", 36.0)]),
    ("Cancelled my old gym and joined PureGym, £25 a month", [("PureGym", 25.0)]),
    ("Cancelled Disney and Hulu, £7.99 a month", []),
    ("Subscriptions: cancelled Disney, £7.99 a month", []),
    ("Used to pay £30 a month for the gym, now walks 12 miles", []),
])
def test_what_stands_in_a_sentence_is_named(text, standing):
    got = [(a.name, a.value) for a in standing_amounts.read(text) if not a.over]
    assert got == standing


def test_what_is_paid_in_all_names_the_thing_not_the_amount():
    said = _said("how much do I pay a month", "£30 a month for the gym. Joined Bannatyne, £12 a month. Water used to be £20 a month, now £25.")
    assert "gym £30 a month" in said and "bannatyne £12 a month" in said and "£67 a month in all" in said, said
    assert "£ month" not in said and "joined" not in said, said


def test_a_long_run_of_it_is_after_a_price_is_read_quickly():
    """"it is" could be taken as one step or as two, so each repeat doubled the ways to read the line (CodeQL, #427)."""
    done = subprocess.run(
        [sys.executable, "-c", "from tessellate.ai.standing_amounts import _NOW; assert not _NOW.match('now ' + 'it is ' * 40 + 'x'); assert _NOW.match(', now it is £36')['n'] == '36'; assert _NOW.match(\" but it's now only £36\")['n'] == '36'"],
        timeout=20, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
