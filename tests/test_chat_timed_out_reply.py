"""L-chat-7739: a turn that ran out of time says the model did not answer in time, not that it (or Ollama) is off."""

from __future__ import annotations

import pytest

from tessellate.ai import librarian
from tessellate.ai.ollama_client import OllamaError
from tessellate.core import deadline


class _Model:
    base_url = "http://127.0.0.1:1"

    def __init__(self, running: bool):
        self.running = running

    def is_running(self):
        return self.running

    def chat(self, *_args, **_kwargs):
        raise OllamaError("The model call was stopped.")

    #: A reply with a thinking cap is read as a stream (`think_limit.enough`).
    chat_stream = chat


class _Manager:
    def chat_model(self):
        return "m"


@pytest.fixture
def out_of_time():
    stop = deadline.Deadline()
    token = deadline._current.set(stop)  # what `deadline.guard` binds for the route
    stop.run_out(1.0)  # as `deadline.guard`'s clock does
    yield
    deadline._current.reset(token)


@pytest.mark.parametrize("running", [True, False])  # after the cut the probe is refused too
def test_a_greeting_past_its_deadline_does_not_say_the_model_is_off(out_of_time, running):
    said, _ = librarian.converse("hello", "greeting", _Manager(), _Model(running))
    #: A server that still answers its probe was cut mid-reply ("ran out"); one that does not is busy (L-chat-7739).
    assert ("seconds for this answer ran out" if running else "did not answer in time") in said and "isn't running" not in said


def test_the_lead_over_the_notes_is_the_busy_one(out_of_time):
    assert librarian.offline_message(_Model(False)) == librarian.BUSY_MESSAGE


def test_with_time_to_spare_an_absent_model_is_still_said_to_be_off():
    assert librarian.converse("hello", "greeting", _Manager(), _Model(False))[0] == librarian.OFFLINE_SMALLTALK
    assert librarian.offline_message(_Model(False)) == librarian.OFFLINE_MESSAGE


def test_the_off_line_names_no_one_provider():
    assert "Ollama" not in librarian.OFFLINE_MESSAGE
