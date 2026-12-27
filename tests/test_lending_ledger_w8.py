"""Money lent and paid back, asked with no model: told as lent, summed, and less what has come back."""

from __future__ import annotations

import pytest

from tests.test_followups_3671_1227 import notebook  # noqa: F401  (the fixture)

NOTES = [
    (40, "Lent Tom £40 for lunch"), (30, "Tom owes me nothing else, he paid for lunch"),
    (25, "Lent Omar £20 for a taxi. He gave it back."), (24, "Lent Nina £60. She paid back £25."),
    (22, "Lent Ravi £30, he has paid me back"), (21, "Lent Bo £12 for stamps"), (19, "Bo returned it"),
    (20, "Lent Sara £15 for cinema"), (0, "Lent Sara another £10 for coffee"),
]


@pytest.mark.parametrize("ask, wants, never", [
    ("how much did I lend Tom", ["You lent Tom £40 for lunch"], ["nothing else", "two things"]),
    ("how much did I lend Omar", ["You lent Omar £20 for a taxi", "come back"], ["Omar owes you"]),
    ("how much does Nina owe me", ["£60", "£25", "£35"], []),
    ("how much did I lend Nina", ["You lent Nina £60", "paid back £25", "£35 is left"], []),
    ("how much did I lend Ravi", ["You lent Ravi £30", "come back"], ["Ravi owes you"]),
    ("how much did I lend Bo", ["You lent Bo £12 for stamps", "come back"], []),
    ("how much have I lent Sara altogether", ["You lent Sara £25 in all"], ["nothing lent", "the another"]),
    ("how much did I lend Sara in total", ["£25 in all"], []),
    ("how much did I lend Sara so far", ["£25 in all"], []),
    ("how much did I lend Sara today", ["Today you lent Sara £10"], ["£15", "the another"]),
    ("how much did I lend Tom today", ["nothing lent to Tom today"], []),
    ("who owes me money", ["£40", "£35", "£15"], ["nothing else", "£20", "£30", "£12"]),
    ("how much am I owed", ["£100 in all"], []),
    ("how much did I lend Sara", ["£25 in all"], ["you meant", "asking"]),
])
def test_money_lent_is_told_as_lent_and_less_what_came_back(notebook, ask, wants, never):  # noqa: F811
    got = notebook(NOTES)(ask)[0]
    for want in wants:
        assert want in got, got
    for wrong in never:
        assert wrong not in got, got
