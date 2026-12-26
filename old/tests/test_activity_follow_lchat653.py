"""L-chat-653: "what did I do today" asked after an answer that cited a note is the day's
activity recap, not a list of notes with the last answer's note attached. A window ask is
its own question: it never inherits the turn before as context. Fixed clock, fake transport."""

from __future__ import annotations

import json
from datetime import date

import pytest

from tessellate.core import clock
from tessellate.entry import manager

DAY = date(2026, 12, 13)


def _run(client, body):
    with client.stream("POST", "/chat/stream", json={"answer_from": "notes", "use_tools": False, **body}) as response:
        return [json.loads(line) for line in response.iter_lines() if line.strip()]


def _said(events):
    return "".join(e.get("delta", "") for e in events if e["type"] == "answer")


@pytest.fixture
def day(client, session, monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: DAY)
    ids = [manager.create_entry(session, f"# Bean note {n}\n\nBeans from the market.").id for n in range(2)]
    session.commit()
    return ids


@pytest.mark.parametrize("follow", ["what did I do today", "stuff done today", "what did I do this week"])
def test_a_window_ask_after_a_cited_answer_is_the_recap(client, day, follow):
    first = _run(client, {"question": "stuff done today"})
    answer = _said(first)
    history = [{"question": "stuff done today", "answer": answer, "frame": {"note_ids": day[:1], "subject": "Bean note 0"}, "objects": ["Bean note 0"]}]
    alone = _said(_run(client, {"question": follow}))
    after = _said(_run(client, {"question": follow, "history": history}))
    assert after == alone, (alone, after)
    assert "attached" not in after.lower()
