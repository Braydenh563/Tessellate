"""Reminders are queryable records (LEDGER L-chat-630): a question in any wording
is read as a query over the reminders (which ones, which columns, what order,
how many), on the shared query reader (L-chat-627), and answered with exactly
what was asked. The hub's probe on 2026-12-13: "which reminders did I finish"
gave the open list, "as a table with due date and status" had no status column,
"what is my next reminder" gave the whole table.

Each question is asked with no model and with one (decision 75): the same rows
and figures either way. Fixed clock: Saturday 12 December 2026, 10:00. The
notebook is the 1212 seed's seven open reminders plus two finished
(`tests/_seed_reminders_1213`): "Book flights to Tokyo" done 19 November,
"Renew gym membership" done 4 December."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import composer_reminder_records as records
from tests._clock import pin_clock
from tests._seed_composer_1212 import NOW, seed
from tests._seed_reminders_1213 import seed_done
from tests.test_chat_quiz_route_l283 import _chat

ALL = ("Book car service", "Renew passport", "Call the bank", "Email the beta testers", "Send Dana the plan",
       "Dentist filling", "Pay rent", "Book flights to Tokyo", "Renew gym membership")
OPEN = ALL[:7]
DONE = ("Renew gym membership", "Book flights to Tokyo")
#: Every reminder, soonest due first.
BY_DUE = ("Book flights to Tokyo", "Renew gym membership", *OPEN)


def _named(text: str) -> list[str]:
    """The reminders an answer names, in the order it names them."""
    return sorted((n for n in ALL if n in text), key=text.index)


@pytest.fixture(params=["none", "model"])
def ask(request, session, monkeypatch):
    if request.param == "model":
        request.getfixturevalue("fake_ollama")
        request.getfixturevalue("fake_embeddings")
        client = request.getfixturevalue("ai_client")
    else:
        client = request.getfixturevalue("client")
    pin_clock(monkeypatch, NOW)
    seed(session)
    seed_done(session)
    return lambda q: _chat(client, q)["text"]


# --- the record source -------------------------------------------------------

def test_a_reminder_is_a_record_with_its_status():
    now = datetime(2026, 12, 12, 10, 0)
    given = [
        {"text": "Late", "due_at": datetime(2026, 12, 9, 9), "done": False, "created_at": datetime(2026, 12, 1)},
        {"text": "Now", "due_at": datetime(2026, 12, 12, 16), "done": False, "created_at": datetime(2026, 12, 7)},
        {"text": "Later", "due_at": datetime(2026, 12, 31, 9), "done": False, "created_at": datetime(2026, 12, 2)},
        {"text": "Ticked", "due_at": datetime(2026, 12, 5, 9), "done": True, "done_at": datetime(2026, 12, 4, 8, 30), "created_at": datetime(2026, 11, 28)},
        {"text": "  ", "due_at": datetime(2026, 12, 5, 9), "done": False},
    ]
    got = records.records(given, now)
    assert [(r["text"], r["status"]) for r in got] == [("Ticked", "done"), ("Late", "overdue"), ("Now", "due today"), ("Later", "ahead")]
    assert got[0]["done"] == datetime(2026, 12, 4, 8, 30) and got[0]["made"] == datetime(2026, 11, 28)
    #: An open reminder has no done time even if a stale stamp is handed over.
    assert records.records([{**given[1], "done_at": datetime(2026, 1, 1)}], now)[0]["done"] is None


def test_every_column_has_a_header_and_a_kind():
    from tessellate.ai import composer_sources

    assert records.SOURCE in composer_sources.SOURCES
    assert set(records.SOURCE.columns) == {"text", "due", "made", "done", "status"}
    assert {c.type for c in records.SOURCE.columns.values()} <= {"text", "time", "word"}


# --- the probe's three questions and their paraphrases ----------------------

#: question -> the reminders the answer names, in order.
FINISHED = {
    "which reminders did I finish": list(DONE),
    "what reminders have I completed": list(DONE),
    "list my done reminders": list(DONE),
    "show me the reminders I ticked off": list(DONE),
    "which reminders are done": list(DONE),
    "completed reminders": list(DONE),
    "which reminders did I finish this month": ["Renew gym membership"],
    "reminders I finished in November": ["Book flights to Tokyo"],
    "which reminders did I finish, oldest first": list(reversed(DONE)),
}


@pytest.mark.parametrize("question", list(FINISHED))
def test_finished_reminders_are_the_done_ones(ask, question):
    said = ask(question)
    assert _named(said) == FINISHED[question], said


@pytest.mark.parametrize("question", ["how many reminders have I finished", "how many reminders did I complete, just the number", "number of done reminders"])
def test_a_count_of_finished_reminders_is_two(ask, question):
    said = ask(question)
    assert not _named(said), said
    assert any(w in said for w in ("2", "two", "Two")), said


def test_finished_reminders_as_a_table_have_the_done_day(ask):
    said = ask("finished reminders as a table with the date I did them")
    assert "| Reminder | Done |" in said, said
    assert "| Renew gym membership | Friday 4 December at 8:30am |" in said and "| Book flights to Tokyo | Thursday 19 November at 6pm |" in said, said


#: question -> (header row, rows in order as "name | cell | cell").
TABLES = {
    "show my reminders as a table with due date and status": ("| Reminder | Due | Status |", BY_DUE),
    "reminders as a table with status": ("| Reminder | Status |", BY_DUE),
    "table of my reminders: name, due date, status": ("| Reminder | Due | Status |", BY_DUE),
    "list all my reminders with their status as a table": ("| Reminder | Status |", BY_DUE),
    "my open reminders as a table with when I made them": ("| Reminder | Made |", OPEN),
    "overdue reminders as a table with due date": ("| Reminder | Due |", ("Book car service", "Renew passport")),
    "reminders as a table with due date and status, latest first": ("| Reminder | Due | Status |", None),
    "reminders due in December as a table with status": ("| Reminder | Status |", BY_DUE[1:]),
}


def _table_names(said: str) -> list[str]:
    return [line.split("|")[1].strip() for line in said.splitlines() if line.startswith("| ") and "---" not in line and not line.startswith("| Reminder")]


@pytest.mark.parametrize("question", list(TABLES))
def test_a_table_has_the_columns_asked(ask, question):
    said = ask(question)
    head, order = TABLES[question]
    assert head in said, said
    names = _table_names(said)
    if order is not None:
        assert names == list(order), said
    if "Status" in head:
        cells = {line.split("|")[-2].strip() for line in said.splitlines() if line.startswith("| ") and "---" not in line and not line.startswith("| Reminder")}
        assert cells <= {"overdue", "due today", "ahead", "done"}, said


def test_the_status_table_reads_each_row(ask):
    said = ask("show my reminders as a table with due date and status")
    rows = [line for line in said.splitlines() if line.startswith("| ") and "---" not in line]
    assert rows[0] == "| Reminder | Due | Status |", said
    assert "| Book flights to Tokyo | Friday 20 November at 9am | done |" in rows, said
    assert "| Call the bank | today at 4pm | due today |" in rows, said
    assert "| Renew passport | yesterday at 9am | overdue |" in rows, said
    assert "| Pay rent | Thursday 31 December at 9am | ahead |" in rows, said
    assert len(rows) == 10, said


def test_latest_first_sorts_by_due_descending(ask):
    names = _table_names(ask("reminders as a table with due date and status, latest first"))
    assert names[0] == "Pay rent" and names[-1] == "Book flights to Tokyo", names


#: question -> the one reminder named.
NEXT = {
    "what is my next reminder": "Call the bank",
    "what's my next reminder": "Call the bank",
    "next reminder": "Call the bank",
    "which reminder is next": "Call the bank",
    "what reminder comes up next": "Call the bank",
    "when is my next reminder": "Call the bank",
    "what is my last reminder": "Pay rent",
    "which reminder did I make first": "Book flights to Tokyo",
    "the most recent reminder I set": "Send Dana the plan",
}


@pytest.mark.parametrize("question", list(NEXT))
def test_one_reminder_asked_is_one_named(ask, question):
    said = ask(question)
    assert _named(said) == [NEXT[question]], said


def test_the_next_reminder_says_when(ask):
    said = ask("what is my next reminder")
    assert "today at 4pm" in said, said


def test_the_next_two_reminders(ask):
    assert _named(ask("what are my next two reminders")) == ["Call the bank", "Email the beta testers"]


# --- the reminder answers that were right stay as they are -------------------

def test_the_overdue_count_and_the_month_stay(ask):
    assert "2" in ask("how many reminders are overdue") or "two" in ask("how many reminders are overdue").lower()
    month = ask("what reminders are due this month")
    assert _named(month) == ["Book car service", "Renew passport", "Call the bank", "Email the beta testers", "Send Dana the plan", "Dentist filling", "Pay rent"], month


def test_the_open_list_stays_open(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    seed(session)
    seed_done(session)
    listed = _chat(client, "what reminders do I have")["text"]
    assert listed.startswith("You have seven open reminders: one due today, two overdue and four later."), listed
    assert _named(listed) == list(OPEN), listed
