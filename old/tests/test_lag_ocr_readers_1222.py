"""The owner's lag log (2026-12-22, item 2): `GET /ocr-readers` took 5041 ms.

The route asked Tesseract for its version and languages and the model runner for its list inside
the request, the list twice over; a runner heard from in the last half minute that then hung cost
the list's whole five second timeout. The look is a thread's now: an ask waits a quarter of a
second for it, then serves the last answer with `checking`, and `settled` waits for the truth.
No clock is read here: the slow look is an Event the test holds.
"""

from __future__ import annotations

import threading

import pytest

from tessellate.ai.ollama_client import OllamaError
from tessellate.api import routes_files_ocr as readers
from tests._app_js import frontend_text


@pytest.fixture(autouse=True)
def _nothing_known(monkeypatch):
    monkeypatch.setattr(readers.READERS_ANSWER, "_known", None)


def _hold(monkeypatch):
    """A look that does not finish until the test lets it."""
    real, go = readers._look_at_readers, threading.Event()
    monkeypatch.setattr(readers.READERS_ANSWER, "budget", 0.0)
    monkeypatch.setattr(readers.READERS_ANSWER, "look", lambda: (go.wait(20), real())[1])
    return go


def test_a_slow_look_serves_the_last_answer_and_settled_waits(ai_client, fake_ollama, monkeypatch):
    fake_ollama.installed = [{"name": "llava:latest"}]
    fake_ollama.capabilities_declared = ["vision"]
    first = ai_client.get("/ocr-readers").json()
    assert (first["vision_model"], first["checking"]) == ("llava:latest", False)
    go = _hold(monkeypatch)
    fake_ollama.installed = [{"name": "glm-ocr:latest"}]
    last = ai_client.get("/ocr-readers").json()
    assert (last["vision_model"], last["checking"]) == ("llava:latest", True), "the ask waited for the look"
    go.set()
    now = ai_client.get("/ocr-readers?settled=1").json()
    assert (now["vision_model"], now["checking"]) == ("glm-ocr:latest", False)


def test_another_managers_answer_is_never_served(ai_client, monkeypatch):
    monkeypatch.setattr(readers.READERS_ANSWER, "_known", (object(), readers.OcrReadersOut(vision_model="someone-elses")))
    assert ai_client.get("/ocr-readers").json()["vision_model"] != "someone-elses"


def test_a_hung_runner_is_asked_for_its_list_once(ai_client, fake_ollama, monkeypatch):
    asked = []

    def hung():
        asked.append(1)
        raise OllamaError("timed out")

    monkeypatch.setattr(fake_ollama, "list_models", hung)
    body = ai_client.get("/ocr-readers").json()
    assert body["vision"] is False
    assert len(asked) == 1, f"the list was asked for {len(asked)} times, a timeout each"


def test_a_look_that_fails_is_an_error_to_whoever_waited(ai_client, monkeypatch):
    def broken():
        raise RuntimeError("no")

    monkeypatch.setattr(readers.READERS_ANSWER, "look", broken)
    with pytest.raises(RuntimeError):
        readers.READERS_ANSWER.ask()


def test_the_picker_asks_again_when_told_the_look_is_running():
    js = frontend_text("js/library-ocr-workspace.js")
    assert "if (ocrReaders?.checking && !settled) ocrLoadReaders(true);" in js
    assert '"/ocr-readers?settled=1"' in js
