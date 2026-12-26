"""A sentence with no month word skips the date recogniser (L-general-2205) and reads the same."""

from __future__ import annotations

from datetime import date

import pytest

from tessellate.ai import composer_money_records as money
from tessellate.ai import recognise


@pytest.mark.parametrize("sentence", [
    "Spent $6.50 on coffee, 14 on lunch", "Paid rent 1200 on the 3rd", "in January I spent 40", "last month 90 on food",
    "this month: 12 bus", "Sept 22 groceries 50", "Q1 budget 300", "monthly gym 30", "no date at all 5",
])
def test_the_skip_changes_no_answer(sentence, monkeypatch):
    written = date(2026, 12, 21)
    fast = money._said_month(sentence, written)
    calls = []
    real = recognise.recognise
    monkeypatch.setattr(recognise, "recognise", lambda *a, **k: calls.append(1) or real(*a, **k))
    money._said_month(sentence, written)
    if not calls:  # skipped: the full read must agree that there is no month
        monkeypatch.setattr(recognise, "recognise", real)
        starts = [s for s in real(sentence, now=__import__("datetime").datetime(2026, 12, 21)) if s.kind == "range" and s.value[2] == "month"]
        assert starts == [] and fast is None
