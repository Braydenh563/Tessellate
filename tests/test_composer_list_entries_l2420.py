"""L-chat-2420: a list line such as "Gym 30" is not a date heading, so a later entry can be the answer."""

from __future__ import annotations

import pytest

from tessellate.ai import composer_ask
from tessellate.entry import manager
from tests.test_composer_short_answers_l2236 import _ask

_BILLS = "# Bills\n\nNetflix 12.99\nSpotify 10.99\nGym 30\nPhone 25"


@pytest.mark.parametrize(("question", "price", "other"), [("how much is the gym", "30", "12.99"), ("how much is the phone", "25", "12.99")])
def test_a_later_entry_of_a_list_is_the_answer(client, session, question, price, other):
    manager.create_entry(session, _BILLS)
    session.commit()
    said = _ask(client, question)
    assert price in said and other not in said, said


def test_a_bare_entry_word_leads_with_that_entry(client, session):
    manager.create_entry(session, _BILLS)
    session.commit()
    said = _ask(client, "gym")
    assert said.startswith("Gym 30"), said


@pytest.mark.parametrize(("line", "heading"), [
    ("Gym 30", False), ("Phone 25", False), ("Rent 30", False), ("12 eggs", False), ("Saturday 24 October.", True),
    ("Diary: Saturday 24 October.", True), ("October 24, 2026", True), ("Sept 3", True), ("12 Jan", True), ("3rd Sept", True), ("Page 3 2026", False), ("25 miles", False),
])
def test_only_a_real_month_makes_a_day_heading(line, heading):
    assert bool(composer_ask.DAY_HEADING.match(line)) is heading
