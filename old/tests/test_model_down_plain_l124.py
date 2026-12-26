"""A model that is not running is said once, in the app's own words (L-general-124, 131).

The owner's log had Ollama down and a link reason asked for: ERROR with a full
traceback and a 500 "Couldn't generate a reason right now". The Settings
templates panel showed the provider's own text, "The model (llama3.2) couldn't
answer this: ProviderError('Ollama is not running at http://127.0.0.1:11434')".
One mapping (`ai/model_errors.py`) answers both, and every status line that
shows a model failure reads it.
"""

from __future__ import annotations

import logging

from tests._app_js import frontend_text

from tessellate.ai import librarian, model_errors
from tessellate.ai.provider import ProviderError

DOWN = "Ollama is not running at http://127.0.0.1:11434"


def _down(*_args, **_kwargs):
    raise ProviderError(DOWN)


def _linked_pair(client) -> tuple[int, int]:
    a = client.post("/entries", json={"content": "Lisbon trip notes"}).json()["id"]
    b = client.post("/entries", json={"content": "Lisbon packing list"}).json()["id"]
    made = client.post(f"/entries/{a}/links", json={"target_id": b, "reason": "same trip"})
    assert made.status_code == 200, made.text
    return a, made.json()["links"][0]["link_id"]


def test_a_link_reason_with_no_model_is_a_quiet_503(ai_client, fake_ollama, caplog):
    fake_ollama.chat = _down
    entry_id, link_id = _linked_pair(ai_client)
    with caplog.at_level(logging.DEBUG):
        reply = ai_client.post(f"/entries/{entry_id}/links/{link_id}/generate-reason")
    assert reply.status_code == 503
    assert reply.json()["detail"] == model_errors.NO_MODEL_LINE
    assert "127.0.0.1" not in reply.text and "ProviderError" not in reply.text
    # One warning, no traceback, nothing at error level.
    records = [r for r in caplog.records if "link reason" in r.getMessage()]
    assert len(records) == 1 and records[0].levelno == logging.WARNING and records[0].exc_info is None
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR and r.name.startswith("tessellate")]


def test_a_model_that_answers_badly_is_one_plain_line_too(ai_client, fake_ollama):
    def refuses(*_a, **_k):
        raise ProviderError("Chat with 'x' failed: 404 model not found")

    fake_ollama.chat = refuses
    entry_id, link_id = _linked_pair(ai_client)
    reply = ai_client.post(f"/entries/{entry_id}/links/{link_id}/generate-reason")
    assert reply.status_code == 503
    assert reply.json()["detail"] == model_errors.FAILED_LINE


def test_the_templates_draft_shows_the_no_model_line(ai_client, fake_ollama):
    fake_ollama.chat = _down
    body = ai_client.post("/templates/draft", json={"name": "Journal"}).json()
    assert body["content"] == ""
    assert body["reason"] == model_errors.NO_MODEL_LINE
    assert "ProviderError" not in body["reason"] and "127.0.0.1" not in body["reason"]


def test_model_error_message_never_carries_the_raw_error():
    for error in (ProviderError(DOWN), RuntimeError("secret path /home/me/x"), ConnectionError("refused")):
        said = librarian.model_error_message("llama3.2", error)
        assert said in (model_errors.NO_MODEL_LINE, model_errors.FAILED_LINE), said
    assert librarian.model_error_message("m", ProviderError(DOWN)) == model_errors.NO_MODEL_LINE


def test_the_generate_button_is_not_offered_with_no_model():
    source = frontend_text("graph-popup.js")
    assert "modelStatus?.ollama_running === false" in source
    assert model_errors.NO_MODEL_LINE.split(".")[0] in source
