"""LEDGER L-chat-628: money asked like a database. The owner, 2026-12-13:
"I can ask for details in whatever wording and exact specifications and
details and it should be able to give it to me how I want", then "make it
work for money, runs and reminders too".

The row's probe questions on the 1212 notebook, then eight or more
paraphrases of each (other wording, columns, sort orders, months, "as a
table", "just the number"): each answers exactly what was asked, with the
right figures and nothing else. Fixed clock."""

from __future__ import annotations

import pytest

from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import _chat


@pytest.fixture
def ask(client, session, monkeypatch):
    from tests._seed_composer_1212 import NOW, seed

    pin_clock(monkeypatch, NOW)
    seed(session)
    return lambda q: _chat(client, q)["text"]


def _no_other(said: str, *words: str) -> None:
    low = said.lower()
    for word in words:
        assert word not in low, (word, said)


GROCERIES_BY_MONTH = [
    "list every amount I spent on groceries by month",
    "groceries by month",
    "show my groceries spending month by month",
    "what did I spend on groceries each month",
    "list my grocery amounts per month",
    "how much went on groceries every month",
    "groceries for each month please",
    "give me all my groceries figures by month",
    "monthly groceries",
]


@pytest.mark.parametrize("q", GROCERIES_BY_MONTH)
def test_groceries_by_month(ask, q):
    said = ask(q)
    assert "October" in said and "November" in said and said.index("October") < said.index("November"), said
    assert "$420" in said and "$380" in said, said
    _no_other(said, "eating out", "rent", "found no", "$160", "$90")


def test_groceries_by_month_newest_first(ask):
    said = ask("groceries by month, newest first")
    assert said.index("November") < said.index("October") and "$380" in said and "$420" in said, said


def test_groceries_by_month_as_a_table(ask):
    said = ask("groceries by month as a table")
    assert "| Month | Groceries |" in said and "| October 2026 | $420 |" in said and "| November 2026 | $380 |" in said, said


BUDGET_TABLE = [
    "budgets as a table with month, groceries and eating out",
    "show my budgets in a table: month, groceries, eating out",
    "table of my budgets with columns month, groceries and eating out",
    "make a table of groceries and eating out by month",
    "groceries and eating out per month as a table",
    "put my budgets in a table with the month, groceries and eating out",
    "a table with month, groceries and eating out from my budgets",
    "can you tabulate groceries and eating out by month",
]


@pytest.mark.parametrize("q", BUDGET_TABLE)
def test_budget_table(ask, q):
    said = ask(q)
    assert "| Month | Groceries | Eating out |" in said, said
    assert "| October 2026 | $420 | $160 |" in said and "| November 2026 | $380 | $90 |" in said, said
    _no_other(said, "rent", "1,800", "found no")


def test_budget_table_with_rent_first_and_newest_first(ask):
    said = ask("budgets as a table with month, rent and groceries, newest first")
    assert "| Month | Rent | Groceries |" in said, said
    assert said.index("| November 2026 | $1,800 | $380 |") < said.index("| October 2026 | $1,800 | $420 |"), said
    _no_other(said, "eating out")


BIGGEST_NOVEMBER = [
    "biggest expense in November",
    "what was my biggest expense in November",
    "largest amount I spent in November",
    "my most expensive thing in November",
    "highest cost in November",
    "what cost the most in November",
    "top expense last month",
    "in November, what was the biggest expense",
    "biggest November expense",
]


@pytest.mark.parametrize("q", BIGGEST_NOVEMBER)
def test_biggest_in_november(ask, q):
    said = ask(q)
    assert "rent" in said.lower() and "$1,800" in said and "November" in said, said
    _no_other(said, "groceries", "eating out", "$380", "found no", "$1,950")


def test_smallest_in_november(ask):
    said = ask("smallest expense in November")
    assert "eating out" in said.lower() and "$90" in said, said
    _no_other(said, "groceries", "$1,800")


def test_biggest_just_the_number(ask):
    assert ask("biggest expense in November, just the number").strip().rstrip(".") == "$1,800"


RENT_CHANGED = [
    "how much has my rent changed",
    "how has my rent changed over time",
    "has my rent gone up",
    "rent over time",
    "list every change to my rent",
    "how did my rent change",
    "by how much did my rent go up",
    "show the history of my rent",
    "what has my rent been",
]


@pytest.mark.parametrize("q", RENT_CHANGED)
def test_rent_changed(ask, q):
    said = ask(q)
    assert "$1,800" in said and "$1,950" in said and said.index("$1,800") < said.index("$1,950"), said
    assert "January" in said, said
    _no_other(said, "groceries", "eating out", "found no")


def test_rent_change_just_the_number(ask):
    assert ask("how much has my rent gone up, just the number").strip().rstrip(".") == "$150"


EATING_OUT_TOTAL = [
    "eating out in total",
    "how much did I spend on eating out altogether",
    "total eating out",
    "what does eating out add up to",
    "sum of my eating out",
    "eating out, total across all months",
    "how much have I spent eating out in total",
    "my total eating out spending",
]


@pytest.mark.parametrize("q", EATING_OUT_TOTAL)
def test_eating_out_total(ask, q):
    said = ask(q)
    assert "$250" in said, said
    _no_other(said, "groceries", "rent", "found no")


def test_eating_out_total_just_the_number(ask):
    assert ask("eating out in total, just the number").strip().rstrip(".") == "$250"


def test_eating_out_in_october_only(ask):
    said = ask("how much did I spend on eating out in October")
    assert "$160" in said, said
    _no_other(said, "$90", "$250", "groceries")


def test_average_groceries(ask):
    said = ask("average groceries per month")
    assert "$400" in said, said
    _no_other(said, "eating out", "rent")


def test_amounts_sorted_by_size(ask):
    said = ask("list my November amounts, biggest first")
    assert said.index("$1,800") < said.index("$380") < said.index("$90"), said
    _no_other(said, "October", "$420")


def test_how_many_amounts(ask):
    said = ask("how many amounts did I record in October")
    #: Rent's $1,800 is said twice for October (its rate and the budget): one amount.
    assert said.startswith("Three amounts in October"), said


#: Parity (CHAT_PLAN decision 75): with a model up, the same rows and the
#: same answer are handed to it as facts.
@pytest.mark.parametrize(("q", "want"), [
    ("biggest expense in November", "rent, $1,800"),
    ("eating out in total", "$250"),
    ("budgets as a table with month, groceries and eating out", "| October 2026 | $420 | $160 |"),
    ("how much has my rent changed", "up $150"),
])
def test_with_a_model_the_same_answer_is_facts(session, q, want):
    from tessellate.api import chat_extra
    from tests._seed_composer_1212 import NOW, seed

    seed(session)
    #: The records' answer is read before either path splits (`chat_extra.record_events`, decision 75).
    said = "".join(e.get("delta", "") for e in chat_extra.record_events(session, q, now=NOW) or [])
    assert want in said, said


def test_a_question_that_is_not_money_is_left_alone(session):
    from tessellate.api import chat_extra
    from tests._seed_composer_1212 import NOW, seed

    seed(session)
    assert chat_extra.money_events(session, "list my runs by month", now=NOW) is None
    assert chat_extra.money_events(session, "what is my rent", now=NOW) is None


def test_the_three_biggest_through_the_shared_reader(ask):
    """A number, a sort, a compare: the records reader's clauses over the money table (L-chat-631)."""
    said = ask("my three biggest expenses")
    assert said.startswith("The three largest amounts:") and "$1,950" in said and said.count("$1,800") == 2, said
    _no_other(said, "$420", "$160")


def test_amounts_over_a_figure_in_a_month(ask):
    said = ask("amounts over $200 in November")
    assert said.startswith("Two amounts over 200 in November") and "$1,800" in said and "$380" in said, said
    _no_other(said, "$90", "$420", "about 200")


def test_spending_by_category(ask):
    said = ask("spending by category")
    assert "| Category |" in said and "| groceries | 2 |" in said and "| eating out | 2 |" in said, said


def test_a_compare_is_not_a_subject(session):
    """'notes over 300 words' is a compare, never a search for "300" (the shared reader, found on money)."""
    from tessellate.ai import composer_records, composer_sources, query_answer, query_kinds
    from tests._seed_composer_1212 import NOW

    q = composer_records.parse("amounts over $200", NOW.date(), composer_sources.SOURCES)
    assert q.table == "money" and q.subject == "" and q.where[0].op == ">" and q.where[0].value == 200
    read = query_answer.understood("notes over 300 words", query_kinds.Book(session, NOW))
    assert [(c.key, c.op, c.value) for c in read.conds] == [("words", "over", 300)]
