"""L-chat-1103 part 3: a whole-notebook scan that stops at its cap says older notes were left out.

The cap (`composer_money_scan.SCAN_HITS`) is not raised; the answer owns up to it."""

from __future__ import annotations

import json
from datetime import datetime

from tessellate.ai import composer_money
from tessellate.ai import composer_money_scan
from tessellate.entry import manager
from tests._clock import pin_clock

NOW = datetime(2026, 10, 30, 12, 0)


def _ask(client, question: str) -> str:
    text = ""
    with client.stream("POST", "/chat/stream", json={"question": question, "answer_from": "notes", "notes_only": True, "use_tools": False}) as response:
        for line in response.iter_lines():
            if line.strip() and (event := json.loads(line))["type"] == "answer":
                text += event["delta"]
    return text


def _seed(session, count: int) -> None:
    for i in range(count):
        entry = manager.create_entry(session, f"# Coffee {i}\n\nSpent £{i + 1} on coffee.")
        entry.created_at = entry.updated_at = datetime(2026, 10, 1 + i % 28, 9, 0)
    session.commit()


def test_a_scan_past_the_cap_says_older_spending_was_left_out(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    _seed(session, composer_money_scan.SCAN_HITS + 50)
    text = _ask(client, "how much did I spend on coffee")
    assert "Older spending was left out" in text and str(composer_money_scan.SCAN_HITS) in text, text


def test_a_notebook_inside_the_cap_adds_no_notice(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    _seed(session, 30)
    assert "left out" not in _ask(client, "how much did I spend on coffee")


def test_exactly_the_cap_is_not_left_out(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    _seed(session, composer_money_scan.SCAN_HITS)
    assert "left out" not in _ask(client, "how much did I spend on coffee")


def test_the_scan_reports_one_more_than_it_keeps():
    class _Note:
        def __init__(self, i):
            self.content = f"Spent £{i} on tea"

    notes = [_Note(i) for i in range(composer_money_scan.SCAN_HITS + 1)]
    page = lambda limit, offset: notes[offset : offset + limit]  # noqa: E731
    kept = composer_money.recorded_notes(page)
    assert len(kept) == composer_money_scan.SCAN_HITS and kept.left_out
    assert not composer_money.recorded_notes(lambda limit, offset: notes[: composer_money_scan.SCAN_HITS][offset : offset + limit]).left_out


def test_amounts_with_no_match_for_the_subject_say_they_could_not_tell(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    manager.create_entry(session, "# Coffee\n\nSpent £4 on coffee.")
    manager.create_entry(session, "# Train\n\nSpent £20 on train tickets.")
    session.commit()
    for question in ("how much did I spend on boats", "how much have I spent on boats?", "what did I spend on boats"):
        text = _ask(client, question)
        assert "could not tell which were" in text and "boats" in text, (question, text)
        assert "I found no amounts spent" not in text, (question, text)


def test_a_notebook_with_no_amounts_still_says_no_amounts(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    manager.create_entry(session, "# Walk\n\nWent for a walk by the river.")
    session.commit()
    text = _ask(client, "how much did I spend on boats")
    assert "could not tell" not in text, text
