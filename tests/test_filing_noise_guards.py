"""L-general-5706: a note is not run through a rule whose word it does not hold.

`filing_noise.without_senses` is read for every note a page lists (its tag reasons), and nine regular expressions
over each was about a third of a cold `GET /entries`. The guards may only skip work: every case the rules answer
must still be answered."""

from __future__ import annotations

import pytest

from tessellate.ai import filing_noise

CASES = [
    ("My SELF-assessment is due", "My tax return is due"),
    ("Stocks and flows of the loop", "  and flows of the loop"),
    ("Backlog triage today", "  today"),
    ("Quote from Ali 18,500", "  from Ali 18,500"),
    ("Get two other quotes", "Get two other  "),
    ("Reading is a town", "  is a town"),
    ("The train to Reading", "The train to  "),
    ("Kyneton\nis a town", " \nis a town"),
    ("We ran out of milk", "We   out of milk"),
    ("The cafe is run by Sam", "The cafe is  by Sam"),
    ("Mum shares her recipes", "Mum   her recipes"),
    ("Book the flights early", "  the flights early"),
    ("Hotel was 250 a night", "Hotel was 250 "),
]


@pytest.mark.parametrize("said, left", CASES)
def test_each_rule_still_answers_its_own_words(said, left):
    assert filing_noise.without_senses(said) == left


def test_a_note_holding_none_of_the_words_is_read_by_no_rule(monkeypatch):
    class Untouched:
        def sub(self, *_args):
            raise AssertionError("a rule ran over a note without its word")

    for name in ("_SELF_ASSESSMENT", "_WORK_SENSE", "_QUOTE_PRICE", "_PLACE", "_RUN_VERB", "_RUN_BY", "_SHARES_VERB", "_BOOK_VERB", "_PRICE_NIGHT"):
        monkeypatch.setattr(filing_noise, name, Untouched())
    assert filing_noise.without_senses("Golf on Monday, then a meal.") == "Golf on Monday, then a meal."
