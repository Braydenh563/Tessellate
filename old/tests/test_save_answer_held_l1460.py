"""L-chat-1460: "save that as a note" after an answer is the app's own card,
model or none. Measured on Qwen2.5-1.5B on llama-server (real inference,
2026-12-21): left to the model it saved nothing in 4 of 4, at a 600 or a
4000 character answer clip alike. The app holds the answer word for word."""

import json

import pytest

from tessellate.ai import starter_acts

ANSWER = "1. Water deeply twice a week.\n\n5. Watch for blight after warm wet spells."
HISTORY = [{"question": "how do I look after my tomatoes", "answer": ANSWER}]


def _events(client, question):
    with client.stream("POST", "/chat/stream", json={"question": question, "history": HISTORY, "use_tools": True}) as r:
        assert r.status_code == 200
        return [json.loads(line) for line in r.iter_lines() if line.strip()]


@pytest.mark.parametrize("said", ["save that as a note", "Now save that as a note.", "keep this in a new note", "save the last answer"])
def test_the_wordings_read_as_saving_the_answer(said):
    assert starter_acts.read(said) == ("save_answer", {})


@pytest.mark.parametrize("said", ["save that", "save the plumber note", "keep it short"])
def test_other_wordings_are_not_read(said):
    assert starter_acts.read(said) is None


def test_with_a_model_the_card_holds_the_answer_word_for_word(ai_client):
    card = next(e for e in _events(ai_client, "save that as a note") if e.get("type") == "act")
    content = card["steps"][0]["arguments"]["content"]
    assert card["steps"][0]["name"] == "create_note"
    assert content.endswith(ANSWER) and content.startswith("# how do I look after my tomatoes")


def test_with_a_model_other_starters_stay_the_agents(ai_client):
    assert not any(e.get("type") == "act" for e in _events(ai_client, "What is due?"))
