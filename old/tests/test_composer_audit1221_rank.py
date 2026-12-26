"""Ranking: the defining note leads (audit-1221 C-11; LEDGER L-chat-2232). Fixed clock."""

from __future__ import annotations

import datetime as dt

import pytest

from tessellate.entry import manager
from tests._clock import pin_clock
from tests.test_composer_route_688 import _ask

NOW = dt.datetime(2026, 10, 29, 10, 0, 0)
D = dt.datetime


@pytest.fixture
def notebook(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)

    def build(notes):
        for text, when in notes:
            entry = manager.create_entry(session, text, "Personal")
            entry.created_at = entry.updated_at = when
        session.commit()

        def go(question: str, chat: bool = False) -> str:
            kw = {} if chat else {"notes_only": True, "answer_from": "notes"}
            return _ask(client, question, **kw)["text"]

        return go

    return build


MODES = pytest.mark.parametrize("chat", [False, True], ids=["ask", "chat"])


@MODES
def test_2232_summary_leads_with_the_note_that_defines_the_subject(notebook, chat):
    go = notebook([
        ("# Running shoes\n\nBought new running shoes at the shop. Replace every 600km.", D(2026, 10, 25, 9)),
        ("# Race calendar\n\nRunning club race on 8 November.", D(2026, 10, 24, 9)),
        ("# Running\n\nRunning plan: three runs a week, a long run on Sunday, and one rest day. Build slowly.", D(2026, 10, 20, 9)),
    ])
    t = go("summarize my running notes", chat)
    assert t.index("three runs a week") < t.index("new running shoes")


@MODES
def test_2232_a_note_all_about_the_subject_leads_one_that_names_it_once(notebook, chat):
    go = notebook([
        ("# Gear\n\nNew running shoes from the shop. Replace every 600km.", D(2026, 10, 25, 9)),
        ("# Marathon plan\n\nRunning plan: three runs a week. Long running day on Sunday. Easy running the rest.", D(2026, 10, 20, 9)),
    ])
    t = go("summarize my running notes", chat)
    assert t.index("three runs a week") < t.index("New running shoes")


@MODES
def test_2232_key_points_leave_out_a_note_that_only_mentions_the_subject(notebook, chat):
    go = notebook([
        ("# Harbor\n\nHarbor is the sailing club project. The berth fees are due in spring.", D(2026, 10, 20, 9)),
        ("# Harbor timeline\n\nHarbor survey is done. Permits next.", D(2026, 10, 21, 9)),
        ("# Book list\n\nThe Old Man and the Sea is a book about a harbor town and a fisherman.", D(2026, 10, 22, 9)),
    ])
    t = go("key points of Harbor", chat)
    assert "Old Man" not in t and "fisherman" not in t
