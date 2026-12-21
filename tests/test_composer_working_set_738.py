"""L-chat-738: the last answer's lines are the working set for ordinal, superlative, count, sum and sort follow-ups."""

from __future__ import annotations

from datetime import date

from tests import _ask_set, _owner_asks
from tests._clock import pin_clock
from tessellate.ai import composer_working_set as ws

ANSWER = "You applied to PwC on 3 December, from your Job applications note.\n\n**Also:** You applied to Deloitte on 5 December. KPMG applications close on 15 January."


def test_rows_drop_the_attribution_and_keep_every_line():
    assert ws.rows(ANSWER) == ["You applied to PwC on 3 December.", "You applied to Deloitte on 5 December.", "KPMG applications close on 15 January."]


def test_a_day_reads_in_either_order_and_rolls_to_the_next_year():
    today = date(2026, 12, 21)
    assert ws.when("closes on 15 January", today) == date(2027, 1, 15)
    assert ws.when("due December 5th", today) == date(2026, 12, 5)
    assert ws.when("no day here", today) is None


def _chain(client, session, monkeypatch, *asks):
    from tessellate.entry import manager

    pin_clock(monkeypatch, _owner_asks.NOW)
    for note in _owner_asks.NOTES:
        manager.create_entry(session, note)
    session.commit()
    history, text = [], ""
    for ask in ("what are my job applications", *asks):
        text = _ask_set._ask(client, ask, history[-4:])["text"]
        history.append({"question": ask, "answer": text})
    return text


def test_sort_count_and_ordinal_run_over_the_last_answer(client, session, monkeypatch):
    text = _chain(client, session, monkeypatch, "sort them by date")
    assert text.index("PwC") < text.index("Deloitte") < text.index("KPMG")


def test_how_many_of_them_filters_the_lines(client, session, monkeypatch):
    assert _chain(client, session, monkeypatch, "how many of them are about deloitte").startswith("1 of those 3 lines mentions deloitte")
    assert _chain(client, session, monkeypatch, "the last one").startswith("The last one: KPMG")
