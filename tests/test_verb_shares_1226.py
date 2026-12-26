"""The verb "shares" and "stocks" is not money: "Mum shares her recipes" was held as Investing, so a model's right answer was thrown away."""

from __future__ import annotations

import pytest

from tessellate.ai import lexical_hold, taxonomy


@pytest.mark.parametrize("said", [
    "Mum shares her recipes with us", "Priya shares the notes doc before class", "The flat shares a kitchen",
    "A timer that locks your phone and shares the streak with friends", "Dad stocks the freezer every Sunday", "The corner shop stocks our jam",
])
def test_a_note_that_uses_the_verb_is_not_held_as_money(said):
    assert "Investing" not in taxonomy.topic_hits(said)
    assert lexical_hold.sensitive_subject(said) is None


@pytest.mark.parametrize("said", ["Sold my shares in BHP", "Shares fell today", "Bought shares with the bonus", "Stocks and bonds are both down", "Check the price of my stocks", "Sold my shares the day before the drop",
    "Sell the BHP shares this week", "Sold 200 shares the day before the results", "Bought 50 shares a month ago", "Move the shares that Dad left me",
    "Check BHP shares this week", "Dividend on the shares their fund holds"])
def test_a_note_about_money_still_waits(said):
    assert lexical_hold.sensitive_subject(said) in {"Investing", "Finance"}
