"""A persona's small talk through the chat stream, no model (the owner
2026-12-13): "hii" to a Tired Wizard came back "Hii. How is your day going?"
with an Evidence chip and generic next questions."""

from __future__ import annotations

import json

import pytest

from tests.test_persona_composer_1207 import _scratch, _seed  # noqa: F401


def _turn(client, question: str, persona: str) -> list[dict]:
    with client.stream("POST", "/chat/stream", json={"question": question, "persona": persona}) as response:
        assert response.status_code == 200
        return [json.loads(line) for line in response.iter_lines() if line.strip()]


def _said(events: list[dict]) -> str:
    return "".join(e.get("delta", "") for e in events if e["type"] == "answer")


@pytest.mark.parametrize("typed", ["hii", "thanks", "how are you", "bye"])
def test_a_persona_answers_small_talk_in_voice_with_nothing_read(client, session, typed):
    _seed(client, session)
    wizard, atlas = _turn(client, typed, "Tired Wizard"), _turn(client, typed, "Atlas")
    said = _said(wizard)
    assert said and said != _said(atlas), (typed, said)
    assert "Hii" not in said, said
    # Nothing was read: no Why trail (the Evidence chip), no grounding, no sources.
    assert not {e["type"] for e in wizard} & {"why", "grounding", "sources"}, [e["type"] for e in wizard]


def test_a_persona_hello_offers_its_starter_asks(client, session):
    _seed(client, session)
    offers = [e["offer"] for e in _turn(client, "hii", "Tired Wizard") if e["type"] == "offer"]
    assert offers and offers[0]["kind"] == "ask" and len(offers[0]["asks"]) == 3, offers


def test_a_written_hello_keeps_the_days_facts_in_the_persona_voice(client, session):
    _seed(client, session)
    said = _said(_turn(client, "hello", "Tired Wizard"))
    assert "Banana bread" in said and not said.startswith("Good afternoon"), said
