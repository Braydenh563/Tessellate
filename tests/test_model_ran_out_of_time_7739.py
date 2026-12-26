"""A turn that runs out of time says so (L-chat-7739). With the server up and still writing, `/chat` said "Ollama doesn't
seem to be running" (it was llama-server) or "Hello. The AI model isn't running", so the person went to start a model that ran."""

from __future__ import annotations

import pytest

from tessellate.ai import general_ask, intent, librarian
from tessellate.ai.ollama_client import OllamaError
from tessellate.core import deadline, deps
from tests.fakes import FakeOllama

NOTES = [{"content": "a joke", "category": "Dad Jokes"}]


class _Cut(FakeOllama):
    """A server that is up and whose reply is cut, by the route's own clock when `late`."""

    def __init__(self, late: float | None = None):
        super().__init__()
        self.late = late

    def chat(self, *args, **kwargs):  # noqa: ANN002, ANN003, ANN201
        if self.late:
            deadline.current().run_out(self.late)
        raise OllamaError("connection closed")

    def chat_stream(self, *args, **kwargs):  # noqa: ANN002, ANN003, ANN201
        """A route with a clock reads the answer as it is written (`ai/whole_answer.py`): cut before its first word."""
        self.chat()
        yield {}


@pytest.fixture
def clock():
    token = deadline._current.set(deadline.Deadline())
    yield
    deadline._current.reset(token)


def test_out_of_time_says_how_long_it_had_and_what_to_do(app_state, clock):
    said, _ = librarian.answer("jokes?", NOTES, deps.get_model_manager(), _Cut(late=60.0))
    assert "60 seconds" in said and "Chat" in said and "smaller model" in said
    assert "running" not in said and "Ollama" not in said


@pytest.mark.parametrize("kind", [intent.SMALLTALK, intent.GENERAL, intent.ABOUT_APP])
def test_a_turn_with_no_notes_out_of_time_says_the_same_and_offers_no_notes(app_state, clock, kind):
    said, _ = librarian.converse("teach me tides", kind, deps.get_model_manager(), _Cut(late=60.0))
    assert "60 seconds" in said and "notes that match" not in said and "isn't running" not in said
    assert not any(mark in said for mark in general_ask.MARKS), "an answer that never came is no general knowledge"


def test_a_call_that_failed_in_time_is_not_a_model_that_is_off(app_state):
    for said, _ in (
        librarian.answer("jokes?", NOTES, deps.get_model_manager(), _Cut()),
        librarian.converse("hello", intent.SMALLTALK, deps.get_model_manager(), _Cut()),
    ):
        assert "isn't running" not in said and "Ollama" not in said and "Settings, Models" in said
        assert librarian.is_apology(said)


def test_every_line_said_for_an_answer_that_never_came_is_told_apart_from_one(app_state, clock):
    late, _ = librarian.answer("jokes?", NOTES, deps.get_model_manager(), _Cut(late=30.0))
    off, _ = librarian.answer("jokes?", NOTES, deps.get_model_manager(), FakeOllama(running=False))
    none, _ = librarian.answer("jokes?", [], deps.get_model_manager(), FakeOllama())
    assert all(map(librarian.is_apology, (late, off, none)))
    assert not librarian.is_apology("Three jokes, all of them old.")


def test_a_week_the_model_could_not_write_is_composed_and_not_kept(ai_client, fake_ollama, monkeypatch):
    """The apology was kept as the week's digest, so it stood there after the model was back."""
    ai_client.post("/entries", json={"content": "Planted the beans."})
    monkeypatch.setattr(type(fake_ollama), "chat", _Cut.chat)
    monkeypatch.setattr(fake_ollama, "late", None, raising=False)
    digest = ai_client.post("/insights/digest").json()["digest"]
    assert not librarian.is_apology(digest) and "Settings, Models" not in digest
