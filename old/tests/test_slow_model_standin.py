"""A slow model does not leave a note in Uncategorised or hold the next save (L-general-602)."""

from __future__ import annotations

import threading

from tessellate.ai import filing_pace
from tessellate.entry import capture, filing_background


def _notebook(client):
    for text in ("sourdough starter feeding", "sourdough loaf proving", "sourdough crumb notes"):
        made = client.post("/entries", json={"content": text, "category": "Baking"})
        assert made.status_code == 201


class _Held:
    """The fake model, held until released: counted, never slept (tests/test_fixed_clock_lint.py)."""

    def __init__(self, fake_ollama, monkeypatch):
        self.release = threading.Event()
        self.answered = []
        real = fake_ollama.chat

        def chat(model, messages, mode=None):
            self.release.wait(10)
            self.answered.append(model)
            return real(model, messages, mode)

        monkeypatch.setattr(fake_ollama, "chat", chat)


def test_a_timed_out_model_stands_in_with_the_words_answer_and_its_reason(ai_client, fake_ollama, fake_embeddings, monkeypatch):
    """`standin Uncategorised 0%` for the whole 6 s and 20 s waits: the words filer answers in milliseconds, with a reason."""
    _notebook(ai_client)
    monkeypatch.setattr(capture, "FOREGROUND_FILING_SECONDS", 0.2)
    monkeypatch.setattr(fake_embeddings, "is_ready", lambda: False)
    held = _Held(fake_ollama, monkeypatch)
    made = ai_client.post("/entries", json={"content": "sourdough starter smells sour"})
    status = ai_client.get(f"/entries/{made.json()['id']}/filing").json()
    waited = not held.answered
    held.release.set()
    assert made.status_code == 201 and waited
    assert status["filing_state"] == "standin" and status["category"] == "Baking", status
    assert status["ai_confidence"] > 0 and "sourdough" in status["why"].lower(), status


def test_the_save_after_a_slow_answer_does_not_wait_for_the_model(ai_client, fake_ollama, monkeypatch):
    """POST /entries took 2.03 s every time with a 6 s model: once an answer ran past the wait, the next save does not wait."""
    monkeypatch.setattr(capture, "FOREGROUND_FILING_SECONDS", 0.2)
    seen = []
    real = filing_background._file_entry_now

    def spy(session, content, on_late_llm=None, model_deadline=None, **kwargs):
        seen.append(model_deadline)
        return real(session, content, on_late_llm=on_late_llm, model_deadline=model_deadline, **kwargs)

    monkeypatch.setattr(filing_background, "_file_entry_now", spy)
    held = _Held(fake_ollama, monkeypatch)
    first = ai_client.post("/entries", json={"content": "first note about lentil soup"})
    assert first.status_code == 201
    assert filing_pace.model_ran_past(fake_ollama, 0.2), "still unanswered counts as slow"
    held.release.set()
    for _ in range(200):
        if held.answered:
            break
        threading.Event().wait(0.01)
    assert filing_pace.model_ran_past(fake_ollama, 0.2), "the late answer took longer than the wait"
    second = ai_client.post("/entries", json={"content": "second note about lentil soup"})
    assert second.status_code == 201
    assert seen == [0.2, capture.SLOW_MODEL_WAIT_SECONDS]


def test_a_model_that_answers_in_time_keeps_the_full_wait(ai_client, fake_ollama, monkeypatch):
    made = ai_client.post("/entries", json={"content": "a quick note about lentil soup"})
    assert made.status_code == 201
    assert not filing_pace.model_ran_past(fake_ollama, capture.FOREGROUND_FILING_SECONDS)
