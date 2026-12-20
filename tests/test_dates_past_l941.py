"""L-chat-941: a past event says how long ago, gaps are absolute, and a written day is never an event day."""

from __future__ import annotations

import datetime as dt
from datetime import date

from tessellate.ai import composer_ahead, composer_figures
from tessellate.entry import manager
from tests._ask_set import _ask
from tests._clock import pin_clock

TODAY = date(2026, 12, 20)


def test_a_gap_is_never_signed():
    assert composer_figures._ahead(date(2026, 11, 9), TODAY) == "41 days ago"  # noqa: SLF001
    assert composer_figures._ahead(date(2027, 1, 11), TODAY) == "22 days away"  # noqa: SLF001


def test_a_fact_that_went_by_says_so():
    assert composer_ahead.gone("Mid sem exam is on 14 December at 2pm", TODAY) == "that was 6 days ago"
    assert composer_ahead.gone("Exam is on 14 April", TODAY) == ""


def test_a_written_day_mark_is_not_an_event():
    assert "today" not in composer_ahead.event_text("You started playing golf in March. (today)")


def test_a_chat_of_dates(client, session, monkeypatch):
    pin_clock(monkeypatch, dt.datetime(2026, 12, 20, 10, 0))
    for category, body in (
        ("Uni", "# Mid sem\n\nACC2100 mid sem exam is on 14 December at 2pm in the sports hall."),
        ("Uni", "# Accounting lecture 4: accruals\n\nAccounting lecture 4 is on 9 November."),
        ("Uni", "Stats exam is 11 January at 2pm, Caulfield campus, building H."),
        ("Hobby", "Started playing golf in March. Handicap is 24."),
    ):
        manager.create_entry(session, body, category)
    session.commit()
    history: list[dict] = []

    def ask(question: str, keep: bool = True) -> str:
        nonlocal history
        history = history if keep else []
        got = _ask(client, question, history[-4:])
        history.append({"question": question, "answer": got["text"], **({"frame": got["frame"]} if got["frame"] else {})})
        return got["text"]

    assert "that was 6 days ago" in ask("when is my mid sem", keep=False)
    ask("when is accounting lecture 4", keep=False)
    ask("when is the stats exam")
    first = ask("which one is first?")
    assert "-41" not in first and "41 days ago" in first, first
    until = ask("how long until then")
    assert until.startswith("Stats exam is 22 days away"), until
    ask("when did I start golf", keep=False)
    assert "That has passed" in ask("how many days until that"), history[-1]
