"""A card answers only who, where and which kind it is written for, and the person's own note leads
(L-chat-8402, second review)."""

from __future__ import annotations

from datetime import date

import pytest

from tessellate.ai import composer_general
from tessellate.entry import manager
from tests.test_composer_route_688 import _ask_personal

DAY = date(2026, 12, 27)


@pytest.mark.parametrize(
    ("question", "must", "never"),
    [
        ("how do i do cpr on an infant", "baby under 1", ""),
        ("what to do if a dog is choking", "vet", "Heimlich"),
        ("should i put something in their mouth during a fit", "**No", ""),
        ("what is the legal drinking age in japan", "I don't know that for", "**18"),
        ("when did world war one end", "1918", "1945"),
        ("what is the tax free allowance in the uk", "12,570", "ISA"),
        ("freezing point of water in kelvin", "273.15", ""),
        ("who was the second man on the moon", "Aldrin", ""),
    ],
)
def test_the_reviewed_questions(question, must, never):
    got = composer_general.answer(question, DAY)
    assert got is not None, question
    assert must.lower() in got.text.lower(), got.text
    assert not never or never.lower() not in got.text.lower(), got.text


def test_the_persons_own_note_wins_over_a_place_in_the_app_and_a_card(client, session):
    manager.create_entry(session, "The generator is in Sam's garage.")
    manager.create_entry(session, "I take one tablet on Sundays. Vitamin D.")
    session.commit()
    assert "Sam's garage" in _ask_personal(client, "where is the generator")[0]
    dose = _ask_personal(client, "how much vitamin d should i take")[0]
    assert dose.index("Sundays") >= 0 and "micrograms" in dose and dose.index("Sundays") < dose.index("micrograms"), dose
