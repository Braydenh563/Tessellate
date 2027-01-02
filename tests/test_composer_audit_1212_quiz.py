"""Composer audit 2026-12-12 row 8 (L-chat-477): a quiz made from the notes is not a note.

After "make a quiz about cloud computing", "what do I know about cloud computing?" said "You mentioned that Q: What
is the word for ..." and its sources moved from two notes to "4 notes · 1 document". Fixed clock."""

from __future__ import annotations

import json

from tessellate.entry import study_sets
from tessellate.entry import manager
from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import NOW, _chat

CLOUD = "# Cloud computing\n\nCloud computing is the delivery of computing services over the internet. IaaS rents servers."


def _quiz(session) -> None:
    cards = [("What is the word for: the delivery of computing services over the internet?", "Cloud computing")]
    study_sets.keep(session, [{"type": "study", "study": {"kind": "quiz", "name": "Cloud computing", "retake": "Quiz me on Cloud computing", "cards": cards}}])
    session.commit()


def _sources(events: dict) -> list[dict]:
    return [r for m in events.get("meta", []) for r in m.get("raw_results") or []]


def test_a_quiz_is_no_source_for_what_i_know(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    manager.create_entry(session, CLOUD, "Uni", tags=["cloud"])
    session.commit()
    before = _chat(client, "what do I know about cloud computing?")
    _quiz(session)
    after = _chat(client, "what do I know about cloud computing?")
    assert "Q:" not in after["text"] and "Quiz" not in after["text"], after["text"]
    assert not [r for r in _sources(after) if r.get("kind") == "document"], json.dumps(_sources(after))[:400]
    assert len(_sources(after)) == len(_sources(before))
