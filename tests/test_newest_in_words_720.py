"""L-general-720: "the dozen notes I wrote most recently" is the newest twelve, model or none.

On a 3B the ask went to the model, which called `read_records` in 0 of 4 turns, because the app's own readers
knew "last 12" and "last twelve" by different number tables and read "most recently" as the last fortnight.
"""

from __future__ import annotations

from datetime import date

import pytest

from tessellate.ai import composer_extra, note_recency
from tessellate.api.chat_extra import record_events
from tests import _seed_composer_1212 as base
from tests._clock import pin_clock

TODAY = date(2026, 12, 12)


def _query(question):
    return composer_extra.composer_records.parse(question, TODAY, composer_extra.composer_sources.SOURCES)


@pytest.mark.parametrize("said, many", [
    ("the last twelve notes I wrote", 12), ("my dozen latest notes", 12), ("my last twenty notes", 20), ("my eleven newest notes", 11),
])
def test_the_recency_reader_knows_the_numbers_the_records_reader_knows(said, many):
    assert note_recency.recency(said).count == many
    assert _query(said).limit == many


@pytest.mark.parametrize("said, many", [
    ("Pull up the dozen notes I wrote most recently.", 12), ("the 5 notes I edited most recently", 5), ("the three notes I added last", 3),
    ("Which twelve notes did I add last", 12), ("what 3 notes have I edited most recently?", 3),
])
def test_most_recently_after_a_count_is_an_order_not_a_window(said, many):
    q = _query(said)
    assert (q.limit, q.order, q.period, q.start) == (many, "newest", "", None)


@pytest.mark.parametrize("said", ["what did I write recently", "notes I wrote recently", "the notes I added last week", "the 3 notes I wrote last week"])
def test_a_window_stays_a_window(said):
    q = _query(said)
    assert q is None or (q.period and q.limit is None)


def test_a_window_in_another_sentence_does_not_cut_the_count():
    q = _query("What have I been writing lately? Show me my twelve most recent notes.")
    assert (q.limit, q.order, q.period) == (12, "newest", "")


@pytest.mark.parametrize("said", ["open my last note", "open the note called last 12", "pull up my passport note"])
def test_one_note_is_still_opened(said):
    from datetime import datetime

    from tessellate.ai import acts

    assert acts.parse(said, datetime(2026, 12, 12))["intent"] in ("open", "open_object")


@pytest.mark.parametrize("said", ["Pull up the dozen notes I wrote most recently.", "Show me my twelve most recent notes.", "bring up my last 12 notes"])
def test_the_app_answers_with_the_same_rows_when_a_model_runs(session, monkeypatch, said):
    pin_clock(monkeypatch, base.NOW)
    base.seed(session)
    want = [r["_note"] for r in record_events(session, "the last 12 notes I wrote", now=base.NOW)[0]["result"]["rows"]]
    found = record_events(session, said, now=base.NOW, model_up=True)
    assert found and [r["_note"] for r in found[0]["result"]["rows"]] == want
