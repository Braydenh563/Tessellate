"""L-chat-7400: a list laid out as it was asked, read by the table reader: a table with named columns, a run of rows, an
order said any way, the day a thing was changed or done, and a field told beside each name."""

from __future__ import annotations

import re

import pytest

from tests import _composer_book as notebook
from tests._rows_1227 import answered


@pytest.fixture
def say(session):
    notebook.add(session)
    return lambda question: answered(session, question, notebook.NOW)


def _header(said: str) -> str:
    return next((line for line in said.splitlines() if line.startswith("| ")), "")


@pytest.mark.parametrize(("question", "header"), [
    ("table of my reminders: name, due date, status", "| Reminder | Due | Status |"),
    ("my boards as a table with kind and items", "| Board | Kind | Items |"),
    ("the last 3 notes as a table with date and category", "| Note | Made | Category |"),
    ("finished reminders as a table with the date I did them", "| Reminder | Finished |"),
])
def test_a_table_has_the_columns_asked_for(say, question, header):
    assert _header(say(question)) == header, say(question)


def test_a_run_of_rows_goes_on_from_the_ones_skipped(say):
    every = [line.split("]")[0] for line in say("show me my last 12 notes").splitlines() if line.startswith("- ")]
    some = [line.split("]")[0] for line in say("skip the first 2 and show me the next 3 notes").splitlines() if line.startswith("- ")]
    assert len(every) == 12 and some == every[2:5]


@pytest.mark.parametrize(("asked", "same_as"), [
    ("my documents from most words to fewest", "sort my documents by words"),
    ("my documents by number of words, highest to lowest", "sort my documents by words"),
    ("Pull up the dozen notes I wrote most recently.", "my last 12 notes"),
    ("What have I been writing lately? Show me my twelve most recent notes.", "my last 12 notes"),
])
def test_one_ask_said_two_ways_is_one_answer(say, asked, same_as):
    said = say(asked)
    assert said and said == say(same_as)


def test_a_field_asked_for_beside_each_name_is_told_in_full(say):
    said = say("notes tagged running with their links")
    assert "links: Marathon plan" in said, said
    assert "due " in say("reminders with their due dates")


def test_the_newest_reminder_made_is_not_the_one_due_next(say):
    assert say("the most recent reminder I set") != say("my next reminder")


@pytest.mark.parametrize("question", ["which notes have a table", "what does the table in my launch note say"])
def test_a_table_in_the_notes_is_not_the_shape_of_the_answer(say, question):
    assert not _header(say(question))


def test_a_board_is_changed_by_what_is_put_on_it(session):
    import datetime as dt

    from tessellate.core.database import Entry
    from tessellate.core.database_models_more import WhiteboardObject

    made, now = dt.datetime(2026, 11, 2), dt.datetime(2026, 12, 13, 10, 0)
    for name in ("Quiet board", "Busy board"):
        session.add(Entry(content=name, is_board=True, created_at=made, updated_at=made))
    session.flush()
    busy = session.query(Entry).filter(Entry.content == "Busy board").one()
    drawn = dt.datetime(2026, 12, 9)
    session.add(WhiteboardObject(board_id=busy.id, kind="text", data="{}", x=0.0, y=0.0, width=9.0, height=9.0, created_at=drawn, updated_at=drawn))
    session.commit()
    said = answered(session, "which boards did I edit in December", now)
    assert "Busy board" in said and "Quiet board" not in said, said


@pytest.mark.parametrize("what", ["reminders", "documents", "goals", "notes"])
def test_rows_skipped_with_no_count_are_left_out(say, what):
    def listed(said):
        return [line for line in said.splitlines() if line.startswith("- ")]

    said = say(f"skip the first 2 {what}")
    total = int(re.search(r" of (\d+), newest first", said)[1])
    assert total > 2 and len(listed(said)) == total - 2, said
    assert f"3 to {total} of {total}" in said


def test_skipping_past_the_end_says_so(say):
    said = say("skip the first 500 reminders")
    assert "none" in said.lower() and "\n- " not in said, said


def test_a_table_of_documents_says_type_and_when_edited(say):
    assert _header(say("documents as a table")) == "| Document | Type | Edited |"


def test_a_finished_reminder_keeps_its_priority_in_its_line(say):
    said = say("done reminders")
    assert "Book the Lisbon flights" in said and "high priority" in said, said
