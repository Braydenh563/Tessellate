"""LEDGER L-chat-937: a money total is the notes' own, and shows its rows.
The audit's notes: "Spent 6.50 on coffee, 14 on lunch and 62 on petrol", "Coffee 5.50", "Coffee 6".
"how much did I spend on coffee" said 11.50 with no rows; the notes hold 18.00. Each clause of a
"spent N on X, N on Y" list is a row, a total lists the rows it summed with their notes, and a
figure the reader could not place makes the total "at least". Fixed clock; model off and on."""

from __future__ import annotations

from datetime import date, datetime

import pytest

from tessellate.ai import composer_money_records as money_records, composer_money_rows as money_rows
from tests import _seed_1031c as c
from tests._clock import pin_clock

NOW = datetime(2026, 12, 20, 10, 0)
NOTES = [
    ("2026-12-12T09:00", "Spent 6.50 on coffee, 14 on lunch and 62 on petrol"),
    ("2026-12-13T09:00", "Coffee 5.50"),
    ("2026-12-18T09:00", "Coffee 6"),
]


def _dicts(notes=NOTES, category="Money", tags=("spending",)) -> list[dict]:
    return [{"id": i, "content": text, "created_at": datetime.fromisoformat(made), "category": category, "tags": list(tags)}
            for i, (made, text) in enumerate(notes, 1)]


def _read(text: str, **note) -> list[tuple]:
    one = {"id": 1, "content": text, "created_at": datetime(2026, 12, 12, 9), "category": "", "tags": [], **note}
    return [(r.category, r.amount) for r in money_records.of_note(one)]


def test_a_spent_list_is_a_row_per_clause():
    assert _read("Spent 6.50 on coffee, 14 on lunch and 62 on petrol") == [("coffee", 6.5), ("lunch", 14.0), ("petrol", 62.0)]


@pytest.mark.parametrize(("text", "rows"), [
    ("Paid 12 for parking and 30 for the tickets.", [("parking", 12.0), ("tickets", 30.0)]),
    ("Spent $6.50 on coffee, 14 on lunch", [("coffee", 6.5), ("lunch", 14.0)]),
    ("I spent 45 on groceries today", [("groceries", 45.0)]),
    ("Spent about 20 on a taxi", [("taxi", 20.0)]),
])
def test_spent_and_paid_clauses_with_no_sign_are_rows(text, rows):
    assert _read(text) == rows


def test_n_on_x_with_no_verb_counts_only_in_a_money_note():
    assert _read("14 on lunch, 62 on petrol") == []
    assert _read("14 on lunch, 62 on petrol", tags=["spending"]) == [("lunch", 14.0), ("petrol", 62.0)]


@pytest.mark.parametrize("text", [
    "Spent 3 hours on the deck and 2 on the fence.",
    "Spent 20 minutes on hold.",
    "Paid back 40 for the tickets.",
    "Got a refund of 20 for the kettle.",
    "Saving 200 for the trip.",
])
def test_time_refunds_and_savings_are_not_spending(text):
    assert _read(text) == []


def test_two_payments_of_the_same_amount_in_a_month_are_two_rows():
    notes = _dicts([("2026-12-13T09:00", "Coffee 6"), ("2026-12-18T09:00", "Coffee 6")])
    assert [(r.category, r.amount) for r in money_records.records(notes)] == [("coffee", 6.0), ("coffee", 6.0)]
    assert "12" in money_rows.answer("how much did I spend on coffee", notes, NOW).split("\n")[0]


def test_the_total_is_all_three_coffees_and_lists_its_rows():
    said = money_rows.answer("how much did I spend on coffee", _dicts(), NOW)
    lead, *rest = said.split("\n")
    assert lead == "Coffee in December comes to 18:"
    rows = [line for line in rest if line.startswith("- ")]
    assert [line.split(" ", 2)[1] for line in rows] == ["6.50", "5.50", "6"]
    assert [f"#/notes/{i}" in line for i, line in enumerate(rows, 1)] == [True, True, True]


def test_just_the_number_stays_one_figure():
    assert money_rows.answer("how much did I spend on coffee", _dicts(), NOW, number=True) == "18"


def test_a_total_over_sentences_and_lines_counts_both():
    notes = _dicts([("2026-12-12T09:00", "Paid $6.50 for coffee at the station."), ("2026-12-13T09:00", "Coffee 5.50")])
    assert money_rows.answer("how much did I spend on coffee", notes, NOW).split("\n")[0] == "Coffee in December comes to $12:"


def test_a_figure_the_reader_could_not_place_makes_it_at_least():
    notes = _dicts(NOTES + [("2026-12-19T09:00", "Coffee with Sam, 2 cups, came to roughly 9 all up")])
    said = money_rows.answer("how much did I spend on coffee", notes, NOW)
    assert said.split("\n")[0] == "Coffee in December comes to at least 18:"
    assert "could not place" in said and "#/notes/4" in said.split("could not place")[1]


def test_a_placed_note_is_not_called_unplaced():
    assert "at least" not in money_rows.answer("how much did I spend on coffee", _dicts(), NOW)


def test_other_months_stay_out_of_a_month_total():
    notes = _dicts(NOTES + [("2026-11-03T09:00", "Coffee 4")])
    said = money_rows.answer("how much did I spend on coffee in December", notes, NOW)
    assert said.split("\n")[0] == "Coffee in December comes to 18:" and "#/notes/4" not in said
    assert {r.month for r in money_records.records(notes)} == {date(2026, 11, 1), date(2026, 12, 1)}


@pytest.fixture
def seeded(session):
    from tessellate.entry import manager

    for made, text in NOTES:
        entry = manager.create_entry(session, text, category_name="Money", tags=["spending"])
        entry.created_at = entry.updated_at = datetime.fromisoformat(made)
    session.commit()


@pytest.mark.parametrize(("question", "lead"), [
    ("how much did I spend on coffee", "Coffee in December comes to 18:"),
    ("how much did I spend on lunch", "Lunch in December comes to 14:"),
    ("how much have I spent on petrol", "Petrol in December comes to 62:"),
])
def test_the_chat_route_says_the_whole_total_with_its_rows(client, seeded, monkeypatch, question, lead):
    go = c.asker(client, monkeypatch, chat=True)
    pin_clock(monkeypatch, NOW)
    said = go(question)[0]
    assert said.split("\n")[0] == lead and "#/notes/" in said


def test_with_a_model_the_same_total_and_rows_are_its_facts(session, seeded):
    """Parity (CHAT_PLAN decision 75): the records' answer is read before either path splits (`chat_extra.record_events`)."""
    from tessellate.api import chat_extra

    said = "".join(e.get("delta", "") for e in chat_extra.record_events(session, "how much did I spend on coffee", now=NOW) or [])
    assert said.split("\n")[0] == "Coffee in December comes to 18:" and said.count("#/notes/") == 3, said


def test_a_second_figure_after_and_is_for_what_follows_it():
    """"Spent $84 on groceries this week and $35 on fuel": the $35 is fuel's.
    The words before it belong to the $84's clause (gold item 15, INBOX 810)."""
    from tessellate.ai import composer_money_records as m

    note = {"id": 17, "content": "Spent $84 on groceries this week and $35 on fuel. Trying to keep food under $100 a week.",
            "created_at": "2026-09-29T10:00:00", "category": "Finance", "tags": []}
    rows = {(r.category, r.amount) for r in m.of_note(note) if r.kind == "spent"}
    assert ("groceries", 84.0) in rows and ("fuel", 35.0) in rows
    assert ("groceries", 35.0) not in rows
