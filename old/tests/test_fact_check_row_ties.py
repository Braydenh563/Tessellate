"""`fact_check.keeps` ties a span or a count to the row or label it names (L-chat-865, L-chat-866)."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import fact_check

NOW = datetime(2026, 10, 27, 9, 30)
FACTS = "- call mum: Wed 28 Oct 2026 9:00\n- pay rent: Thu 29 Oct 2026 10:00\n- book dentist: Fri 20 Nov 2026 11:00"


@pytest.mark.parametrize(
    ("prose", "ok"),
    [
        ("Book dentist is in 24 days.", True),
        ("Pay rent is in 2 days.", True),
        # 22 days is the gap from pay rent to the dentist, not the dentist's own distance from today.
        ("Book dentist is in 22 days.", False),
        ("Call mum is in 22 days.", False),
        # no row named: any span the facts carry stands
        ("Something is in 22 days.", True),
    ],
)
def test_a_span_is_the_one_of_the_row_it_names(prose, ok):
    assert fact_check.keeps(prose, FACTS, "what reminders do I have", {}, False, NOW) is ok


COUNTS_FACTS = "- python: 4 notes\n- travel: 7 notes\n- recipes: 2 notes"


@pytest.mark.parametrize(
    ("prose", "ok"),
    [
        ("Python has 4 notes.", True),
        ("Travel has 7 notes.", True),
        # 7 is a count of notes, but travel's, not python's
        ("Python has 7 notes.", False),
        ("Python has 4 notes and travel has 7 notes.", True),
        ("Python has 4 notes and travel has 2 notes.", False),
    ],
)
def test_a_count_is_the_one_of_the_label_it_names(prose, ok):
    counts = {"note": {"4", "7", "2"}}
    assert fact_check.keeps(prose, COUNTS_FACTS, "which tags have the most notes", counts, False, NOW) is ok
