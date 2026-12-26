"""A turn that runs out of time says so (L-chat-7739). With the server up and still writing, `/chat` said "Ollama doesn't
seem to be running" (it was llama-server) or "Hello. The AI model isn't running", so the person went to start a model that ran."""

from __future__ import annotations

import pytest

from tessellate.ai import general_ask, intent, librarian, whole_answer
from tessellate.ai.ollama_client import OllamaError
from tessellate.core import deadline, deps
from tests.fakes import FakeOllama

NOTES = [{"content": "a joke", "category": "Dad Jokes"}]


class _Cut(FakeOllama):
    """A server that is up and whose reply is cut after `written`, by the route's own clock when `late`."""

    def __init__(self, late: float | None = None, written: str = "", quiet: bool = False):
        super().__init__()
        self.late, self.written, self.quiet = late, written, quiet

    def chat_stream(self, *args, **kwargs):  # noqa: ANN002, ANN003, ANN201
        if self.written:
            yield {"content_delta": self.written}
        if self.late:
            deadline.current().run_out(self.late)
        #: A stream whose connection the clock closed ends without a word on some servers.
        if not self.quiet:
            raise OllamaError("connection closed")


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


@pytest.mark.parametrize("written", ["", "You planted beans. You also"])
def test_a_week_the_model_could_not_write_is_composed_and_not_kept(ai_client, fake_ollama, monkeypatch, written):
    """The apology was kept as the week's digest, so it stood there after the model was back."""
    ai_client.post("/entries", json={"content": "Planted the beans."})
    monkeypatch.setattr(fake_ollama, "chat_stream", _Cut(written=written).chat_stream)
    digest = ai_client.post("/insights/digest").json()["digest"]
    assert not librarian.is_apology(digest) and "Settings, Models" not in digest


LESSON = "A quadratic is ax² + bx + c.\n\n1. Find a, b and c.\n2. Put them in the form"


@pytest.mark.parametrize("quiet", [False, True])
def test_a_lesson_the_clock_cut_keeps_what_was_written(app_state, clock, quiet):
    """"Teach me the quadratic equation" on a slow model wrote for 60 seconds and all of it was thrown away."""
    said, _ = librarian.converse("teach me quadratics", intent.GENERAL, deps.get_model_manager(), _Cut(late=60.0, written=LESSON, quiet=quiet))
    assert said.startswith("A quadratic is ax² + bx + c.") and "1. Find a, b and c." in said
    assert "Put them" not in said and whole_answer.CUT in said
    assert any(mark in said for mark in general_ask.MARKS)
    assert librarian.is_apology(said), "half an answer is not kept as a whole one"


def test_a_notes_answer_the_clock_cut_keeps_what_was_written(app_state, clock):
    said, _ = librarian.answer("jokes?", NOTES, deps.get_model_manager(), _Cut(late=60.0, written="It is a joke. It"))
    assert said.startswith(f"It is a joke.\n\n{whole_answer.CUT}")


def test_a_whole_answer_has_nothing_added(app_state, clock):
    fake = FakeOllama()
    said, _ = librarian.answer("jokes?", NOTES, deps.get_model_manager(), fake)
    assert "seconds" not in said and not librarian.is_apology(said)
