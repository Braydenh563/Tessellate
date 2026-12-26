"""Title-less notes and fragments (audit-1221 C-09, C-10; LEDGER L-chat-2231). Fixed clock."""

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
def test_2231_a_titleless_note_is_not_named_as_a_title(notebook, chat):
    go = notebook([("Easy run 6km before work", D(2026, 10, 22, 9))])
    t = go("what did I write about Easy run 6km before work", chat)
    assert "only its title" not in t and "Easy run 6km before work" in t


@MODES
def test_2231_a_bare_command_is_not_an_orphan_fragment(notebook, chat):
    go = notebook([("Call her on Sundays.", D(2026, 10, 23, 9))])
    t = go("what do I know about Sundays", chat)
    assert ": Call her" not in t and "Call her on Sundays" in t


@MODES
def test_2231_compare_a_subject_with_its_part_shares_the_subject(notebook, chat):
    go = notebook([
        ("# Spanish\n\nLearning Spanish since March. Tutor on Tuesdays.", D(2026, 10, 20, 9)),
        ("# Spanish verbs\n\nSer and estar are the two verbs for to be.", D(2026, 10, 21, 9)),
    ])
    t = go("compare Spanish and Spanish verbs", chat)
    assert "no subject in common" not in t and "share the subject Spanish" in t
