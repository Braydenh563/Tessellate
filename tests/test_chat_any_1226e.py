"""Asks whose answer the app already held and did not find, or that another reader took, through Chat's own route (L-chat-8402)."""

import json
import re
from pathlib import Path

import pytest

from tessellate.ai import app_howto, composer_general, composer_known
from tessellate.ai.composer_money import _standing
from tessellate.entry import manager
from tests.test_chat_any_1226d import TODAY, _chat

ROOT = Path(__file__).resolve().parents[1]
#: Of 554, measured 2026-12-26.
FLOOR = 447
BUDGET = "# Budget\n\nRent £950, food £280, transport £90 a month. Trying to save £200."
LAUNCH = "# Launch party\n\nMaya, Tom and Priya are coming to the launch on 20 January 2027."
BOOKS = "# Book list\n\nTom recommended The Overstory by Richard Powers. Read Piranesi next."


@pytest.fixture
def kept(session):
    for note in (BUDGET, LAUNCH, BOOKS, "# Dentist\n\nCheck-up on 14 January 2027 at 9:30.", "# Sourdough\n\nProof overnight in the fridge.", "# Boiler\n\nServiced on 3 March 2026 by Raj, £85."):
        manager.create_entry(session, note)
    session.commit()


@pytest.mark.parametrize("ask,held,never", [
    ("what do i spend on food", "food £280 a month", "transport"),
    ("what do i spend each month", "£1,320 a month in all", "December"),
    ("who is coming to the launch", "Maya, Tom and Priya", "say nothing"),
    ("what was that book someone recommended to me", "The Overstory", "say nothing"),
    ("is there anything about money", "Budget", "general knowledge"),
    ("turn this into bullet points: we need milk, eggs and bread, then call the bank, and book the dentist", "- Milk\n- Eggs\n- Bread\n- Call the bank\n- Book the dentist", "Thanks for telling me"),
    ("whats the difference between weather and climate", "climate is what you expect", "Turn on"),
    ("will it rain today", "The weather is not something this app knows by itself", "Pick by mood"),
    ("whats the weather today", "The weather is not something this app knows by itself", "general knowledge"),
    ("is it safe to eat chicken thats been out on the counter overnight", "Throw it out", "Sourdough"),
    ("radiator is hot at the bottom and cold at the top", "trapped air", "Raj"),
    ("how do i set a reminder that repeats every week", "a repeat (once, daily, weekly or monthly)", "I found no reminders"),
])
def test_chat_answers_it(client, kept, ask, held, never):
    said = _chat(client, ask)
    assert held in said and never not in said, said


@pytest.mark.parametrize("ask,held", [
    ("my js keeps saying undefined is not a function what does that even mean", "call something as a function"),
    ("how long do you boil an egg so the yolk is still jammy", "**7 to 8** for jammy"),
    ("substitute for buttermilk in pancakes", "lemon juice"),
    ("i have 3 exams in 10 days how should i split revision", "Study timetable, 10 days"),
    ("4 exams next week how do i divide my time", "Study timetable, 7 days"),
])
def test_what_is_told_at_length_finds_its_answer(ask, held):
    made = composer_general.answer(ask, TODAY)
    assert made is not None and held in made.text and "closest I have" not in made.text, made


@pytest.mark.parametrize("ask,never", [
    ("how do i cook the chicken that was left out of the freezer to thaw", "Throw it out"),
    ("whats the exchange rate for yen", "price of one currency"),
    ("my friend cheated at chess and now i have 3 bishops", "bishop"),
])
def test_a_longer_question_on_something_else_is_not_the_cards(ask, never):
    found = composer_known.nearest(ask)
    assert not (found and found[1]) or never not in found[0]["answer"]


def test_a_run_says_its_period_once_and_a_payment_in_it_is_none():
    assert [(rate.value, rate.per) for _, rate in _standing("Rent £950, food £280 and transport £90 a month.")] == [(950, "month"), (280, "month"), (90, "month")]
    assert [rate.value for _, rate in _standing("I paid £40, and rent is £950 a month.")] == [950]
    assert [rate.value for _, rate in _standing("Rent is $300 a week and I earn $420 a week.")] == [300]


@pytest.mark.parametrize("ask,own", [("how do i set a reminder that repeats every week", True), ("how do i see reminders due this week", True), ("how do i delete that", False), ("how do i do this", False)])
def test_a_that_of_its_own_points_at_nothing_before(ask, own):
    assert app_howto.standalone(ask) is own


def test_a_key_is_never_met_by_a_longer_word_made_of_two():
    assert not composer_known._met("butter", "buttermilk") and composer_known._met("friend", "friendship") and composer_known._met("procrastinat", "procrastinating")


def test_the_general_reader_keeps_what_it_has_won():
    """Every open ask of the marked set with a check of its own (`must`), through the general reader alone; the notebook's readers
    and the acts answer most of the rest. The floor only goes up."""
    rows = [r for r in json.loads((ROOT / "tests/fixtures/composer/any_1226.json").read_text(encoding="utf-8"))["rows"] if r["set"] != "held" and r.get("must")]
    right = 0
    for row in rows:
        made = composer_general.answer(row["ask"], TODAY)
        right += made is not None and all(re.search(check, made.text, re.I | re.S) for check in row["must"].split(";;"))
    assert len(rows) == 554 and right >= FLOOR, right
