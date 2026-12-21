"""L-chat-1894: a best score, a follow up with nothing open, a need-then-ask, and which is newest."""

from __future__ import annotations

from tests import _ask_set, _owner_asks
from tests._clock import pin_clock
from tessellate.ai import question_need


def _seed(session, monkeypatch):
    from tessellate.entry import manager

    pin_clock(monkeypatch, _owner_asks.NOW)
    for note in _owner_asks.NOTES:
        manager.create_entry(session, note)
    session.commit()


def test_a_best_golf_score_is_the_lowest_round_not_the_spending(client, session, monkeypatch):
    _seed(session, monkeypatch)
    text = _ask_set._ask(client, "what's my best golf score", [])["text"]
    assert text.startswith("Your best golf score is 98")


def test_follow_up_with_nothing_open_reads_the_notes_not_all_clear(client, session, monkeypatch):
    _seed(session, monkeypatch)
    text = _ask_set._ask(client, "do I need to follow up on anything?", [])["text"]
    assert "Deloitte" in text and "All clear" not in text


def test_a_need_then_a_question_is_the_question():
    assert question_need.ask_after_need("i need to figure out what to study, what exams are coming up?") == "what exams are coming up?"
    assert question_need.ask_after_need("what exams are coming up?") == "what exams are coming up?"


def test_which_is_newest_is_the_latest_day_that_has_come_in_the_last_list(client, session, monkeypatch):
    _seed(session, monkeypatch)
    history, text = [], ""
    for ask in ("what are my job applications", "and the second one?", "which is newest?"):
        text = _ask_set._ask(client, ask, history[-4:])["text"]
        history.append({"question": ask, "answer": text})
    assert "Deloitte on 5 December" in text and "newest" in text
