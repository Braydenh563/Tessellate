"""A question that is not about the notes is simply answered, on every surface (the owner, 2026-12-26: "I tried asking it
to teach me the quadratic equation but since it didnt have anythign to do with any of my notes it refused"). The model
is a stand-in: what is proved here is which brief and which notes it is handed, and what the app says around it."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tessellate.ai import agent_policy, general_ask, librarian

TABLE = json.loads((Path(__file__).parent / "fixtures" / "chat" / "general_1226.json").read_text())
REPLY = "Zebra reply from the model."
SURFACES = {
    "chat": {"use_tools": False},
    "agent": {"use_tools": True},
    "ask": {"use_tools": False, "notes_only": True},
}
MARKS = general_ask.MARKS
#: Bare subjects: Ask looks these up, and the agent's own brief lets it search first and then teach.
BARE = [q for q in TABLE["general"] if general_ask.is_topic(q) and not general_ask.is_general(q)]


def _events(client, question: str, **body) -> list[dict]:
    with client.stream("POST", "/chat/stream", json={"question": question, **body}) as reply:
        assert reply.status_code == 200
        return [json.loads(line) for line in reply.iter_lines() if line]


def _said(events: list[dict]) -> str:
    text = ""
    for event in events:
        if event["type"] == "answer_final":
            text = event["text"]
        elif event["type"] == "answer":
            text += event.get("delta", "")
    return text


def _prompt(fake, question: str, client, **body) -> tuple[str, str]:
    """What the model was last handed for the turn, and what the person read."""
    chats, rounds = len(fake.chat_calls), len(fake.tool_rounds)
    said = _said(_events(client, question, **body))
    calls = [c for c in fake.chat_calls[chats:] if "filing assistant" not in c[0]["content"].lower()] + fake.tool_rounds[rounds:]
    return " ".join(str(m["content"]) for m in calls[-1]) if calls else "", said


def _sent(prompt: str) -> list[str]:
    return [note for note in TABLE["notes"] if note[:18] in prompt]


@pytest.fixture
def notebook(ai_client, fake_ollama):
    fake_ollama.librarian_reply = REPLY
    for note in TABLE["notes"]:
        saved = ai_client.post("/entries", json={"content": note})
        assert saved.status_code < 300
    return ai_client


def test_the_table_is_as_wide_as_the_brief_asked():
    assert len(TABLE["general"]) >= 40
    assert len(TABLE["own"]) >= 15


@pytest.mark.parametrize("surface", SURFACES)
def test_a_general_request_is_taught(notebook, fake_ollama, surface):
    """The model gets the brief that lets it teach, and no note that has nothing to do with it."""
    wrong = []
    for question in TABLE["general"]:
        if surface != "chat" and question in BARE:
            continue
        prompt, said = _prompt(fake_ollama, question, notebook, **SURFACES[surface])
        bearing = _sent(prompt)
        taught = librarian.GENERAL_BRIEF in prompt or bool(bearing)
        if not taught or len(bearing) > 1 or REPLY.rstrip(".") not in said:
            wrong.append((question, len(bearing), said[:90]))
    assert not wrong


@pytest.mark.parametrize("surface", SURFACES)
def test_a_question_about_the_person_still_reads_their_notes(notebook, fake_ollama, surface):
    wrong = []
    for row in TABLE["own"]:
        prompt, said = _prompt(fake_ollama, row["ask"], notebook, **SURFACES[surface])
        if not any(row["note"].lower() in text.lower() for text in [*_sent(prompt), said]) or librarian.GENERAL_BRIEF in prompt:
            wrong.append((row["ask"], _sent(prompt), said[:90]))
    assert not wrong


@pytest.mark.parametrize("surface", SURFACES)
def test_a_lesson_keeps_the_note_that_bears_on_it(notebook, fake_ollama, surface):
    for row in TABLE["bearing"]:
        prompt, _said_ = _prompt(fake_ollama, row["ask"], notebook, **SURFACES[surface])
        assert any(row["note"] in note for note in _sent(prompt)), row["ask"]


@pytest.mark.parametrize("surface", SURFACES)
def test_a_personal_fact_no_note_holds_is_never_put_to_what_the_model_knows(notebook, fake_ollama, surface):
    for question in TABLE["own_missing"]:
        prompt, said = _prompt(fake_ollama, question, notebook, **SURFACES[surface])
        assert librarian.GENERAL_BRIEF not in prompt, question
        assert not any(mark in said for mark in MARKS), question


@pytest.mark.parametrize("surface", ["chat", "ask"])
@pytest.mark.parametrize("question, mark", [
    ("teach me the quadratic equation", general_ask.NOT_FROM_NOTES),
    ("when is the piano lesson", general_ask.A_GUESS),
    ("write me a poem about autumn", general_ask.WRITTEN),
])
def test_the_reply_says_once_where_it_came_from(notebook, surface, question, mark):
    said = _said(_events(notebook, question, **SURFACES[surface]))
    assert said.count(mark) == 1
    assert sum(said.count(m) for m in MARKS) == 1


def test_a_model_that_failed_is_not_marked_as_an_answer(notebook, fake_ollama, monkeypatch):
    from tessellate.ai.provider import ProviderError

    def fails(*_args, **_kwargs):
        raise ProviderError("connection refused")
        yield

    monkeypatch.setattr(fake_ollama, "chat_stream", fails)
    said = _said(_events(notebook, "teach me the quadratic equation", use_tools=False))
    assert said and not any(mark in said for mark in MARKS)


def test_from_your_notes_is_kept_and_offers_one_press(notebook, fake_ollama):
    """The choice stands: no model is asked. The press asks the same question of the model."""
    chats = len(fake_ollama.chat_calls)
    events = _events(notebook, "write me a poem about autumn", notes_only=True, answer_from="notes")
    assert REPLY not in _said(events)
    assert not [c for c in fake_ollama.chat_calls[chats:] if librarian.GENERAL_BRIEF in str(c[0]["content"])]
    asks = [ask for e in events if e["type"] == "offer" for ask in e["offer"].get("asks", [])]
    assert asks == [general_ask.offered("write me a poem about autumn")]
    prompt, said = _prompt(fake_ollama, asks[0], notebook, notes_only=True, answer_from="notes")
    assert librarian.GENERAL_BRIEF in prompt and REPLY.rstrip(".") in said
    assert general_ask.FROM_KNOWLEDGE not in prompt


def test_one_lesson_in_two_halves_is_asked_once(notebook, fake_ollama):
    prompt, said = _prompt(fake_ollama, "what is recursion and how does it work", notebook, use_tools=False)
    assert "what is recursion and how does it work" in prompt
    assert said.count(REPLY.rstrip(".")) == 1


def test_a_trip_to_plan_is_not_the_days_ahead(notebook, fake_ollama):
    prompt, _ = _prompt(fake_ollama, "plan a three day trip to Rome", notebook, use_tools=False)
    assert librarian.GENERAL_BRIEF in prompt and "Nothing is dated" not in prompt


def test_the_agent_leaves_a_question_of_today_to_the_web(notebook, fake_ollama, monkeypatch):
    from tessellate.ai import utilities

    monkeypatch.setattr(utilities, "web_on", lambda: True)
    prompt, _ = _prompt(fake_ollama, "what is the latest news about Mars", notebook, use_tools=True)
    assert librarian.GENERAL_BRIEF not in prompt
    prompt, _ = _prompt(fake_ollama, "teach me the quadratic equation", notebook, use_tools=True)
    assert librarian.GENERAL_BRIEF in prompt
    assert agent_policy.AGENT_GROUNDING not in prompt
