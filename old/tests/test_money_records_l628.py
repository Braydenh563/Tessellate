"""LEDGER L-chat-628: money read once into records (month, category, amount,
kind, note), so a question is a query over rows. Pure: no database, no clock."""

from __future__ import annotations

from datetime import date

from tessellate.ai import composer_money_records as money_records
from tests._seed_money_1213 import as_dicts


def _rows(extra: bool = True):
    return [(r.month, r.category, r.amount, r.kind, r.note) for r in money_records.of_notes(as_dicts(extra))]


def test_the_1212_budgets_and_rents_are_rows():
    assert _rows(extra=False) == [
        (date(2026, 10, 1), "rent", 1800.0, "rate", "Rent is $1,800 a month."),
        (date(2026, 10, 1), "rent", 1800.0, "budget", "Budget October"),
        (date(2026, 10, 1), "groceries", 420.0, "budget", "Budget October"),
        (date(2026, 10, 1), "eating out", 160.0, "budget", "Budget October"),
        (date(2026, 11, 1), "rent", 1800.0, "budget", "Budget November"),
        (date(2026, 11, 1), "groceries", 380.0, "budget", "Budget November"),
        (date(2026, 11, 1), "eating out", 90.0, "budget", "Budget November"),
        (date(2027, 1, 1), "rent", 1950.0, "change", "Rent goes up to $1,950 in January."),
    ]


def test_a_bare_figure_takes_the_notebooks_sign():
    assert {r.currency for r in money_records.of_notes(as_dicts(False))} == {"$"}


def test_spending_sentences_are_rows_and_refunds_debts_goals_are_not():
    rows = _rows()
    assert (date(2026, 12, 1), "groceries", 62.0, "spent", "Paid $62 for groceries at the market.") in rows
    assert (date(2026, 12, 1), "eating out", 35.0, "spent", "Spent $35 on eating out with Sam.") in rows
    assert (date(2026, 6, 1), "rent", 1700.0, "rate", "Rent is $1,700 a month.") in rows
    said = {r[4] for r in rows}
    assert not said & {"Got a $20 refund for the broken kettle.", "I owe Jonas $40 for the concert tickets.", "Goals for this year"}


def test_figures_that_are_not_money_are_not_rows():
    """Runs, lifts, nights, recipe steps and exam days hold figures and no money."""
    assert {r[1] for r in _rows()} == {"rent", "groceries", "eating out"}


def test_a_month_named_ahead_of_the_writing_is_next_year():
    """"Rent goes up to $1,950 in January", written in December: January 2027."""
    note = {"id": 1, "content": "Rent goes up to $1,950 in January.", "created_at": "2026-12-02T10:00:00", "category": "Money", "tags": []}
    assert money_records.of_note(note)[0].month == date(2027, 1, 1)


def test_a_title_month_written_early_the_next_year_is_last_year():
    note = {"id": 1, "content": "# Budget December\n\nRent 1800. Groceries 400.", "created_at": "2027-01-02T10:00:00", "category": "", "tags": ["budget"]}
    assert {r.month for r in money_records.of_note(note)} == {date(2026, 12, 1)}


def test_label_lines_count_only_in_a_money_note():
    gym = {"id": 1, "content": "Squat 80. Bench 60.", "created_at": "2026-11-01T10:00:00", "category": "Health", "tags": ["gym"]}
    bills = {"id": 2, "content": "Squat 80. Bench 60.", "created_at": "2026-11-01T10:00:00", "category": "Health", "tags": ["bills"]}
    assert money_records.of_note(gym) == [] and len(money_records.of_note(bills)) == 2
