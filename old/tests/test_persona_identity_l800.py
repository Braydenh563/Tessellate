"""L-chat-800: under a persona the assistant says who that persona is, and persona questions are answered from the persona list."""

from __future__ import annotations

import json

import pytest

from tessellate.ai import persona_identity
from tessellate.core import deps

WHO = ("who are you", "who am i talking to", "tell me about yourself", "introduce yourself", "what's your name")
WHICH = ("which persona are you", "what persona is this")
LIST = ("what personas are there", "which personas do you have", "list the personas")
IS = ("are you the coach", "are you a coach")


def _ask(client, question: str, persona: str = "Coach") -> str:
    out = []
    with client.stream("POST", "/chat/stream", json={"question": question, "persona": persona}) as response:
        assert response.status_code == 200
        out = [json.loads(line) for line in response.iter_lines() if line.strip()]
    return "".join(e["delta"] for e in out if e["type"] == "answer")


@pytest.mark.parametrize("question", WHO + WHICH + LIST + IS)
def test_the_unit_answer_names_the_persona_never_atlas_alone(question: str) -> None:
    said = persona_identity.answer(question, "Coach", ["Atlas", "Coach", "Analyst"], [], "s")
    assert "Coach" in said and not said.startswith("I'm Atlas"), said


def test_atlas_and_unrelated_questions_are_left_alone() -> None:
    assert persona_identity.answer("who are you", "Atlas", ["Atlas"], [], "") == ""
    assert persona_identity.answer("what did I do on monday", "Coach", ["Coach"], [], "") == ""
    assert persona_identity.answer("are you sure", "Coach", ["Coach"], [], "") == ""


@pytest.mark.parametrize("question", WHO + WHICH + LIST + IS)
def test_chat_answers_identity_as_the_persona(client, question: str) -> None:
    deps.get_config().set_preference("active_persona", "Coach")
    said = _ask(client, question)
    assert "Coach" in said, said
    assert "couldn't find anything" not in said and "general knowledge" not in said, said
