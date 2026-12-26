"""Decisions asked about like a database (LEDGER L-chat-627).

The owner, 2026-12-13: "It needs to be like an sql database where I can ask
for details in whatever wording and exact specifications and details and it
should be able to give it to me how I want." The hub's probe on the 1212 seed
plus a third reporting note got 0 of 10 right ("list every time I changed my
mind about the reporting service" said "I found no change of mind"). Every
probe question is pinned here, then more wordings of the same asks, each with
no model and with one (decision 75). Fixed clock."""

from __future__ import annotations

from datetime import datetime

import pytest

from tests._clock import pin_clock
from tests._seed_composer_1212 import NOW, seed
from tests.test_chat_quiz_route_l283 import _chat

THIRD = "Back to MongoDB for the reporting service's raw event log; Postgres stays for the reports."


def _book(session, monkeypatch) -> dict[str, int]:
    from tessellate.entry import manager

    pin_clock(monkeypatch, NOW)
    ids = seed(session)
    entry = manager.create_entry(session, THIRD, category_name="Work", tags=["reporting"])
    entry.created_at = entry.updated_at = datetime(2026, 12, 6, 10)
    session.commit()
    ids["third"] = entry.id
    return ids


@pytest.fixture(params=["none", "model"])
def ask(request, session, monkeypatch):
    """Ask with no model, or with a model up (the same answer, decision 75)."""
    if request.param == "model":
        request.getfixturevalue("fake_ollama")
        client = request.getfixturevalue("ai_client")
    else:
        client = request.getfixturevalue("client")
    ids = _book(session, monkeypatch)
    return lambda q: _chat(client, q)["text"], ids


def _link(ids: dict, key: str) -> str:
    return f"(#/notes/{ids[key]})"


DB, CHANGED, SYNC, DANA = "Database choice", "Changed my mind: we use Postgres, not MongoDB, for the reporting service.", "Project sync", "1:1 with Dana"


def _changes(said: str, ids: dict, subject: str) -> None:
    lines = said.split("\n")
    assert lines[0] == f"You changed your mind about {subject} twice, oldest first:", said
    assert lines[2].startswith("- 25 November: Postgres for the reporting service, replacing MongoDB [**"), said
    assert lines[2].endswith(_link(ids, CHANGED)), said
    assert lines[3].startswith("- 6 December: MongoDB for the reporting service's raw event log, replacing Postgres (Postgres stays for the reports) [**"), said
    assert lines[3].endswith(_link(ids, "third")), said
    assert len(lines) == 4, said


@pytest.mark.parametrize("question", [
    "list every time I changed my mind about the reporting service",
    "every time I changed my mind about the reporting service",
    "show me all the times I changed my decision on the reporting service",
    "list my changes of mind about the database",
])
def test_every_change_of_mind_on_one_subject(ask, question):
    said = ask[0](question)
    _changes(said, ask[1], "the database" if "database" in question else "the reporting service")


@pytest.mark.parametrize("question", [
    "how many times did I change my decision about the reporting service",
    "how often have I changed my mind about the reporting service",
])
def test_how_many_times(ask, question):
    said = ask[0](question)
    assert said == ("You changed your mind about the reporting service twice: on 25 November, from MongoDB to Postgres for the "
                    "reporting service and on 6 December, from Postgres to MongoDB for the reporting service's raw event log."), said


ALL_NEWEST = ["11 December: hire a contractor for testing", "9 December: Launch moves to 15 January", "9 December: Export moves to January",
              "6 December: MongoDB for the reporting service's raw event log", "25 November: Postgres for the reporting service",
              "1 October: MongoDB for the reporting service"]


def _dated(said: str) -> list[str]:
    return [line[2:] for line in said.split("\n") if line.startswith("- ")]


def _starts(rows: list[str], expected: list[str]) -> None:
    assert len(rows) == len(expected), rows
    for row, want in zip(rows, expected):
        assert row.startswith(want), (row, want)


@pytest.mark.parametrize("question", ["list all my decisions with their dates", "show every decision I made", "what decisions have I made"])
def test_all_decisions_with_dates(ask, question):
    said = ask[0](question)
    assert said.startswith("Six decisions in your notes, newest first:"), said
    _starts(_dated(said), ALL_NEWEST)


@pytest.mark.parametrize("question", ["list my decisions in December", "what did I decide in December", "decisions I made this month"])
def test_decisions_in_a_month(ask, question):
    said = ask[0](question)
    assert said.split("\n")[0] in ("Four decisions in December, newest first:", "Four decisions this month, newest first:"), said
    _starts(_dated(said), ALL_NEWEST[:4])


@pytest.mark.parametrize("question", ["list all my decisions oldest first", "my decisions in chronological order", "show my decisions from oldest to newest"])
def test_oldest_first(ask, question):
    said = ask[0](question)
    assert said.startswith("Six decisions in your notes, oldest first:"), said
    _starts(_dated(said), [ALL_NEWEST[i] for i in (5, 4, 3, 1, 2, 0)])


@pytest.mark.parametrize("question", ["show my decisions as a table with date and choice", "put my decisions in a table with columns date and choice"])
def test_a_table_with_the_named_columns(ask, question):
    said = ask[0](question)
    lines = said.split("\n")
    assert lines[2] == "| Date | Choice |", said
    assert lines[3] == "| --- | --- |", said
    assert lines[4:] == ["| 11 December | hire a contractor |", "| 9 December | 15 January |", "| 9 December | January |",
                         "| 6 December | MongoDB (Postgres stays for the reports) |", "| 25 November | Postgres |", "| 1 October | MongoDB |"], said


def test_a_table_with_every_column_when_none_is_named(ask):
    said = ask[0]("my decisions about the reporting service as a table")
    lines = said.split("\n")
    assert lines[0] == "Three decisions about the reporting service, newest first:", said
    assert lines[2] == "| Date | Subject | Choice | Replaced | Note |", said
    assert lines[4].startswith("| 6 December | reporting service | MongoDB (Postgres stays for the reports) | Postgres | [**"), said
    assert lines[6].startswith("| 1 October | reporting service | MongoDB |  | [**"), said


@pytest.mark.parametrize("question", ["what was my first decision about the database", "my earliest decision on the reporting service"])
def test_the_first_decision(ask, question):
    said = ask[0](question)
    assert said.startswith("Your first decision about the "), said
    assert "was on 1 October: MongoDB for the reporting service [**" in said, said
    assert said.endswith(_link(ask[1], DB) + "."), said


def test_the_latest_decision(ask):
    said = ask[0]("what is my latest decision about the reporting service")
    assert said.startswith("Your last decision about the reporting service was on 6 December: MongoDB for the reporting service's raw event log"), said


@pytest.mark.parametrize("question", ["which decisions did I reverse", "what decisions have I gone back on"])
def test_reversed_decisions(ask, question):
    said = ask[0](question)
    lines = said.split("\n")
    assert lines[0] == "You reversed two decisions in your notes, oldest first:", said
    assert lines[2].startswith("- 1 October: MongoDB for the reporting service, replaced on 25 November by Postgres for the reporting service [**"), said
    assert lines[3].startswith("- 25 November: Postgres for the reporting service, replaced on 6 December by MongoDB for the reporting service's raw event log [**"), said


@pytest.mark.parametrize("question", ["decisions from meetings only", "list the decisions made in meetings", "what did we decide in meetings"])
def test_meetings_only(ask, question):
    said = ask[0](question)
    assert said.startswith("Three decisions from meetings, newest first:"), said
    _starts(_dated(said), ALL_NEWEST[:3])
    assert _link(ask[1], DANA) in said and _link(ask[1], SYNC) in said, said


def test_how_many_decisions_in_a_month(ask):
    said = ask[0]("how many decisions did I make in November")
    assert said.startswith("One decision in November: Postgres for the reporting service (25 November)."), said


def test_nothing_found_says_so(ask):
    said = ask[0]("list my decisions about the garden")
    assert said == "I found no decisions about the garden.", said


def test_a_plain_decision_question_keeps_its_answer(ask):
    """"what did I decide about X" asks one thing: the supersede answer stays (L-chat-485)."""
    said = ask[0]("what did I decide about the reporting service")
    assert not said.startswith(("Three decisions", "Your ")), said
