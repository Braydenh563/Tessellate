"""The answer shown while the model wakes, kept when it fails, is the one the app gives with no model (audit
2026-12-22 a1 harness, fake transport)."""

from __future__ import annotations

import json

import pytest

from tessellate.entry import manager


def _turn(client, question, **more):
    with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": False, **more}) as r:
        return [json.loads(line) for line in r.iter_lines() if line.strip()]


@pytest.fixture
def harbor(session):
    manager.create_entry(session, "# Harbor project\n\nLaunch target is 14 March 2027.\n\nBudget is 40,000 euro.")
    manager.create_entry(session, "# Harbor\n\nNorthwind asked on 23 August whether you can add Apple Pay before the Harbor launch.")
    manager.create_entry(session, "Sourdough for the Harbor launch party?")
    session.commit()


@pytest.mark.parametrize("question", ["when is the Harbor launch?", "what do I know about Harbor?"])
def test_the_draft_leads_as_the_no_model_answer_does(ai_client, fake_ollama, harbor, question):
    draft = next(e for e in _turn(ai_client, question) if e["type"] == "composed_preview")
    fake_ollama.running = False
    alone = "".join(e.get("delta", "") for e in _turn(ai_client, question) if e["type"] == "answer")
    assert draft["text"].split("\n")[0].split(",")[0] == alone.split("\n")[0].split(",")[0], (draft["text"], alone)


def test_the_draft_asks_the_model_nothing(ai_client, fake_ollama, harbor):
    _turn(ai_client, "when is the Harbor launch?")
    assert len(fake_ollama.chat_calls) == 1, "the answer itself, no call spent on the draft"
