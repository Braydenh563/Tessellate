"""L-general-720: "the dozen notes I wrote most recently" is the newest twelve, model or none.

On a 3B the ask went to the model, which called `read_records` in 0 of 4 turns, because the app's own readers
knew "last 12" and "last twelve" by different number tables and read "most recently" as the last fortnight.
"""

from __future__ import annotations


import pytest

from tessellate.ai import note_recency, query_answer, query_kinds
from tessellate.ai.query_read import Plan
from tessellate.api.chat_extra import table_events
from tests import _seed_composer_1212 as base
from tests._clock import pin_clock



@pytest.fixture
def plan(session):
    base.seed(session)
    return lambda question: query_answer.understood(question, query_kinds.Book(session, base.NOW))


def _days(read) -> list:
    return [cond for cond in read.conds if cond.op == "within"]


@pytest.mark.parametrize("said, many", [
    ("the last twelve notes I wrote", 12), ("my dozen latest notes", 12), ("my last twenty notes", 20), ("my eleven newest notes", 11),
])
def test_the_recency_reader_knows_the_numbers_the_records_reader_knows(plan, said, many):
    assert note_recency.recency(said).count == many
    assert plan(said).limit == many


@pytest.mark.parametrize("said, many", [
    ("Pull up the dozen notes I wrote most recently.", 12), ("the 5 notes I edited most recently", 5), ("the three notes I added last", 3),
])
def test_most_recently_after_a_count_is_an_order_not_a_window(plan, said, many):
    read = plan(said)
    assert (read.limit, read.down, _days(read)) == (many, True, [])


@pytest.mark.parametrize("said", ["what did I write recently", "notes I wrote recently", "the notes I added last week", "the 3 notes I wrote last week"])
def test_a_window_stays_a_window(plan, said):
    read = plan(said)
    assert not isinstance(read, Plan) or _days(read)


def test_a_window_in_another_sentence_does_not_cut_the_count(plan):
    read = plan("What have I been writing lately? Show me my twelve most recent notes.")
    assert (read.limit, read.down, _days(read)) == (12, True, [])


@pytest.mark.parametrize("said", ["open my last note", "open the note called last 12", "pull up my passport note"])
def test_one_note_is_still_opened(said):
    from datetime import datetime

    from tessellate.ai import acts

    assert acts.parse(said, datetime(2026, 12, 12))["intent"] in ("open", "open_object")


@pytest.mark.parametrize("said", ["Pull up the dozen notes I wrote most recently.", "Show me my twelve most recent notes.", "bring up my last 12 notes"])
def test_the_app_answers_with_the_same_rows_when_a_model_runs(session, monkeypatch, said):
    pin_clock(monkeypatch, base.NOW)
    base.seed(session)
    want = [r["title"] for r in table_events(session, "the last 12 notes I wrote", None, base.NOW)[0]["result"]["rows"]]
    found = table_events(session, said, None, base.NOW, model_up=True)
    assert found and [r["title"] for r in found[0]["result"]["rows"]] == want
