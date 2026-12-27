"""Regenerating keeps the note that answered (audit 2026-12-22 a1 harness): "when is the Harbor launch?" said 14 March
2027, and every retry said something else from another note."""

from __future__ import annotations

import json

import pytest

from tessellate.entry import manager


def _ask(client, question, attempt):
    body = {"question": question, "answer_from": "notes", "use_tools": False, "attempt": attempt}
    with client.stream("POST", "/chat/stream", json=body) as r:
        events = [json.loads(line) for line in r.iter_lines() if line.strip()]
    return "".join(e.get("delta", "") for e in events if e["type"] == "answer")


@pytest.fixture
def harbor(session):
    manager.create_entry(session, "# Harbor project\n\nLaunch target is 14 March 2027.\n\nBudget is 40,000 euro.")
    manager.create_entry(session, "# Harbor\n\nNorthwind asked on 23 August whether you can add Apple Pay before the Harbor launch.")
    manager.create_entry(session, "# Sourdough\n\nFeed the starter twice a day.")
    session.commit()


@pytest.mark.parametrize("question,fact", [("when is the Harbor launch?", "14 March 2027"), ("what is the Harbor budget?", "40,000"),
                                           ("is the Harbor budget 40,000 euro?", "40,000")])
def test_every_retry_keeps_the_fact(client, session, harbor, question, fact):
    said = [_ask(client, question, attempt) for attempt in range(4)]
    assert all(fact in one for one in said), said
    assert len(set(said)) > 1, "a retry is worded again"
