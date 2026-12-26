"""A count of time is said in the unit it was asked in, and money said in words is money (real-model run, 2026-12-26)."""

from __future__ import annotations

from datetime import date, datetime

import pytest

from tessellate.ai import composer, composer_added, composer_digest, recognise, utilities
from tessellate.ai.recognise_questions import gap_words, unit_asked
from tessellate.ai.recognise_units import worded_money

TODAY = date(2026, 12, 26)
NOTES = [
    {"id": 1, "content": "# Plumber\n\nSam fixed the kitchen tap on 3 December and charged 85 pounds.", "created_at": "2026-12-03T10:00:00"},
    {"id": 2, "content": "# Boiler\n\nServiced on 2 November 2026 by Heatwise.", "created_at": "2026-11-02T10:00:00"},
    {"id": 3, "content": "# Wedding\n\nPriya and Tom, 12 June 2027 at the barn.", "created_at": "2026-12-01T10:00:00"},
]


def _said(question: str, *ids: int) -> str:
    notes = [n for n in NOTES if n["id"] in ids]
    return (composer_digest.answer(question, notes, today=TODAY) or composer.compose(question, notes, today=TODAY))["text"]


@pytest.mark.parametrize(("question", "ids", "gap"), [
    ("how many weeks since the boiler service", (2,), "7 weeks and 5 days (54 days)"),
    ("how many days since the boiler service", (2,), "54 days"),
    ("how many weeks until the wedding", (3,), "24 weeks (168 days)"),
    ("how many months until the wedding", (3,), "5 months and 17 days (168 days)"),
])
def test_a_notes_day_is_counted_in_the_unit_asked(question, ids, gap):
    assert gap in _said(question, *ids)


@pytest.mark.parametrize(("question", "gap"), [
    ("how many weeks until 12 June 2027", "24 weeks (168 days)"),
    ("how many months until 12 June 2027", "5 months and 17 days (168 days)"),
    ("how many days until 12 June 2027", "168 days"),
])
def test_a_calendar_day_is_counted_in_the_unit_asked(question, gap):
    assert gap in "".join(part[1] for part in utilities.answer(question, now=datetime(2026, 12, 26, 10, 0)))


@pytest.mark.parametrize(("question", "unit"), [
    ("how many weeks until the wedding", "weeks"), ("months till release", "months"), ("how long until the wedding", "days"),
    ("how many days until the 3 weeks off", "days"), ("", "days"),
    ("how long until the wedding in weeks?", "weeks"), ("until the wedding, how many weeks?", "weeks"), ("how many sleeps until the 2 weeks off", "days"),
])
def test_the_unit_is_read_before_the_event(question, unit):
    assert unit_asked(question) == unit


@pytest.mark.parametrize(("low", "high", "unit", "said"), [
    (TODAY, date(2026, 12, 27), "weeks", "1 day"),
    (TODAY, date(2027, 1, 2), "weeks", "1 week (7 days)"),
    (TODAY, date(2027, 1, 20), "months", "25 days (3 weeks and 4 days)"),
    (date(2027, 1, 31), date(2027, 2, 28), "months", "1 month (28 days)"),
])
def test_a_gap_shorter_than_the_unit_is_days(low, high, unit, said):
    assert gap_words(low, high, unit) == said


@pytest.mark.parametrize(("text", "sums"), [
    ("Sam charged 85 pounds", [("£", 85.0)]), ("20 euros for lunch", [("€", 20.0)]), ("Rent is 1,150 pounds a month", [("£", 1150.0)]),
    ("Bought 5 pounds of flour", []), ("Bench press 60 pounds, 3 sets", []), ("Lost 6 pounds since May", []), ("85 rand", []),
    ("Lost 5 pounds since the doctor charged me", []), ("Caught a pike of 12 pounds. Bought new line for £4.", [("£", 4.0)]),
    ("Baby was 7 pounds, we paid the midwife", []), ("Bought a 10 pound bag of rice", []),
    ("Paid the man 30 pounds cat sitting", [("£", 30.0)]), ("Paid 40 pounds joint account top up", [("£", 40.0)]), ("Paid 20 pound plate hire", [("£", 20.0)]),
    ("Lost 20 pounds on the horses", [("£", 20.0)]), ("Lost the receipt, it was 12 pounds, paid in cash", [("£", 12.0)]),
    ("The pumpkin weighed 40 pounds at the market.", []), ("He weighed 150 pounds at the casino.", []), ("Bought a 20 pounds bag of potatoes", []),
    ("Won 30 pounds at the races", [("£", 30.0)]), ("Paid 30 pounds for the tennis sets.", [("£", 30.0)]), ("Paid Sam 85 pounds for the body work", [("£", 85.0)]),
])
def test_money_said_in_words(text, sums):
    assert [(sign, value) for sign, value, *_ in worded_money(text)] == [s for s in sums if "£4" not in text]
    assert [(m[2], m[1]) for m in recognise.measures(text) if m[0] == "money"] == sums


@pytest.mark.parametrize("question", ["how much did I pay Sam", "how much did I pay the plumber", "how much have I spent"])
def test_what_was_charged_is_what_was_paid(question):
    said = _said(question, 1)
    assert "£85" in said and "for charged" not in said


@pytest.mark.parametrize("note", [
    "Budget £500. Spent £200.", "Sofa costs £600, deposit £100 paid", "Option A £90 or option B £120",
    "Sold the bike for £80, bought a helmet £30", "Quote from Sam £300. Quote from Ana £450.", "Paid 100 pounds deposit, paid 500 pounds balance",
])
def test_amounts_that_are_no_plain_list_are_not_added_up(note):
    assert composer_added.hint("how much is that in total?", note) == ""
    assert "200 pounds" in composer_added.hint("how much is that in total?", "Trip: 120 pounds for petrol, 80 pounds for food")


def _paid(question: str, *notes: str) -> str:
    held = [{"id": i, "content": text, "created_at": "2026-12-01T10:00:00"} for i, text in enumerate(notes, 1)]
    return (composer_digest.answer(question, held, today=TODAY) or composer.compose(question, held, today=TODAY))["text"]


@pytest.mark.parametrize("amount", ["50 pounds", "£50"])
def test_money_that_came_in_was_not_paid(amount):
    assert "50" not in _paid("how much did I pay Sam", f"Sam paid me {amount} for the old bike.")
    said = _paid("how much have I spent", f"Sold the bike for {amount}. Bought a helmet for £30.")
    assert "£30" in said and "50" not in said and "80" not in said


@pytest.mark.parametrize("notes, total", [
    (["Paid the £12 selling fee on eBay. Bought stamps £3."], "£15"), (["Spent £40 on a sold-out gig ticket. Lunch £8."], "£48"),
    (["Paid £60 for the invoice Sam sent me.", "Lunch £8."], "£60"), (["The dentist sent me an invoice for £75 which I paid.", "Lunch £8."], "£75"),
    (["Bought the sofa from a man selling it for £90."], "£90"),
    (["Got £50 birthday money. Spent £30 on shoes."], "£30"), (["Sam paid £50 into my account. Spent £30 on shoes."], "£30"),
    (["Got £40 in petrol. Spent £8 on lunch."], "£48"), (["Got £25 birthday present for Dad. Spent £8 on lunch."], "£33"), (["Got £50 in vouchers for Jo. Spent £8 on lunch."], "£58"),
    (["Selling fee £12. Spent £8 on stamps."], "£20"), (["£200 came in from Sam. Spent £30 on shoes."], "£30"), (["Sam reimbursed me £30. Spent £12 on lunch."], "£12"),
    (["Received £50 from Sam. Spent £30 on shoes."], "£30"), (["Sam gave me £50 back. Spent £30 on shoes."], "£30"),
])
def test_what_was_paid_counts_and_what_came_in_does_not(notes, total):
    """The words "sold", "selling" and "sent me" are in spending too: the first rule dropped it all (review 1226)."""
    said = _paid("how much have I spent", *notes)
    assert total in said and "£80" not in said


def test_what_i_did_is_no_noun_before_was():
    assert _paid("how many months since I started the job", "Started the new job on 3 August 2026.").startswith("That was 4 months")
