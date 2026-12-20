"""Opt-in fallback endpoints for chat and agent turns (L-chat-829).

Every provider test here runs on a fake transport: these prove the routing
rules (which statuses, which order, when never), not a real server's answers.
"""

from __future__ import annotations

import logging

import pytest
import requests

from tests.fakes_http import FakeResponse, sse

from tessellate.ai import endpoint_fallback
from tessellate.ai.openai_client import OpenAICompatClient

MAIN = "http://10.0.0.1:1234/v1"
SPARE_A = "http://10.0.0.2:1234/v1"
SPARE_B = "http://10.0.0.3:1234/v1"
OK = {"choices": [{"message": {"content": "hi"}}], "usage": {}}


def _client(spares, script, monkeypatch, tmp_path):
    """A client whose transport answers each endpoint from `script` (status, exception or response)."""
    monkeypatch.setenv("TESSELLATE_DATA_DIR", str(tmp_path / "data"))  # a failed turn writes the model log
    calls = []

    def fake_post(url, json=None, headers=None, stream=False, timeout=None):
        calls.append(url.rsplit("/chat/completions", 1)[0])
        step = script[calls[-1]]
        if isinstance(step, BaseException):
            raise step
        return step if not isinstance(step, int) else FakeResponse(payload=OK, status=step)

    monkeypatch.setattr("tessellate.ai.openai_client.requests.post", fake_post)
    return OpenAICompatClient(base_url=MAIN, fallback_urls=spares), calls


def test_off_by_default_a_503_is_not_retried_elsewhere(monkeypatch, tmp_path):
    c, calls = _client([], {MAIN: 503}, monkeypatch, tmp_path)
    with pytest.raises(Exception):
        c.chat("m", [{"role": "user", "content": "x"}])
    #: `chat`'s own silent retry of a transient 5xx stays on the same endpoint.
    assert set(calls) == {MAIN}


@pytest.mark.parametrize("status", [429, 500, 502, 503, 504])
def test_a_listed_status_goes_to_the_next_endpoint(status, monkeypatch, caplog, tmp_path):
    c, calls = _client([SPARE_A, SPARE_B], {MAIN: status, SPARE_A: 200, SPARE_B: 200}, monkeypatch, tmp_path)
    with caplog.at_level(logging.WARNING, logger="tessellate.model"):
        reply = c.chat("m", [{"role": "user", "content": "x"}])
    assert reply["content"] == "hi"
    assert calls == [MAIN, SPARE_A]
    assert f"fallback endpoint {SPARE_A} answered" in caplog.text


def test_fallbacks_run_in_order_and_stop_at_the_first_answer(monkeypatch, tmp_path):
    c, calls = _client([SPARE_A, SPARE_B], {MAIN: 503, SPARE_A: 502, SPARE_B: 200}, monkeypatch, tmp_path)
    c.chat("m", [{"role": "user", "content": "x"}])
    assert calls == [MAIN, SPARE_A, SPARE_B]


@pytest.mark.parametrize("status", [400, 401, 404, 422])
def test_other_statuses_are_never_retried(status, monkeypatch, tmp_path):
    c, calls = _client([SPARE_A], {MAIN: status, SPARE_A: 200}, monkeypatch, tmp_path)
    with pytest.raises(Exception):
        c.chat("m", [{"role": "user", "content": "x"}])
    assert calls == [MAIN]


def test_a_refused_connection_goes_to_the_next_endpoint(monkeypatch, tmp_path):
    c, calls = _client([SPARE_A], {MAIN: requests.ConnectionError("refused"), SPARE_A: 200}, monkeypatch, tmp_path)
    assert c.chat("m", [{"role": "user", "content": "x"}])["content"] == "hi"
    assert calls == [MAIN, SPARE_A]


def test_a_read_timeout_is_not_retried_because_the_model_may_be_mid_answer(monkeypatch, tmp_path):
    c, calls = _client([SPARE_A], {MAIN: requests.ReadTimeout("slow"), SPARE_A: 200}, monkeypatch, tmp_path)
    with pytest.raises(Exception):
        c.chat("m", [{"role": "user", "content": "x"}])
    assert calls == [MAIN]


def test_every_endpoint_failing_raises_the_first_transport_error(monkeypatch, tmp_path):
    err = requests.ConnectionError("refused")
    c, calls = _client([SPARE_A], {MAIN: err, SPARE_A: requests.ConnectionError("also")}, monkeypatch, tmp_path)
    with pytest.raises(Exception):
        c.chat("m", [{"role": "user", "content": "x"}])
    assert calls == [MAIN, SPARE_A]


def test_a_stream_that_opened_fine_is_never_switched_midway(monkeypatch, tmp_path):
    """The opening answered 200: the fallback is not asked even if the body then breaks."""
    lines = sse({"choices": [{"delta": {"content": "par"}}]})
    c, calls = _client([SPARE_A], {MAIN: FakeResponse(lines=lines), SPARE_A: 200}, monkeypatch, tmp_path)
    list(c.chat_stream("m", [{"role": "user", "content": "x"}]))
    assert calls == [MAIN]


def test_the_streamed_tools_path_falls_back_on_open(monkeypatch, tmp_path):
    lines = sse({"choices": [{"delta": {"content": "ok"}}]})
    c, calls = _client([SPARE_A], {MAIN: 503, SPARE_A: FakeResponse(lines=lines)}, monkeypatch, tmp_path)
    list(c.chat_tools_stream("m", [{"role": "user", "content": "x"}], [{"type": "function", "function": {"name": "t"}}]))
    assert SPARE_A in calls and calls[0] == MAIN


def test_clean_urls_keeps_http_only_dedupes_and_caps():
    raw = ["http://a/v1/", "http://a/v1", "ftp://b", "  ", "https://c/v1", "http://d", "http://e", "http://f"]
    assert endpoint_fallback.clean_urls(raw) == ["http://a/v1", "https://c/v1", "http://d", "http://e"]
    assert endpoint_fallback.clean_urls("http://x/v1, http://y/v1") == ["http://x/v1", "http://y/v1"]
    assert endpoint_fallback.clean_urls(None) == []


# --- saving and wiring ------------------------------------------------------


def test_the_endpoint_saves_the_list_and_the_client_carries_it(ai_client, app_state):
    body = ai_client.post(
        "/models/provider",
        json={"provider": "openai", "base_url": "http://127.0.0.1:1234/v1", "fallback_endpoints": ["http://127.0.0.1:8080/v1"]},
    )
    assert body.status_code == 200
    assert app_state.get_preference("llm_fallback_endpoints") == ["http://127.0.0.1:8080/v1"]
    status = ai_client.get("/models/status").json()
    assert status["fallback_endpoints"] == ["http://127.0.0.1:8080/v1"]


def test_a_list_left_out_is_kept_and_an_empty_list_turns_it_off(ai_client, app_state):
    ai_client.post("/models/provider", json={"provider": "openai", "fallback_endpoints": ["http://127.0.0.1:8080/v1"]})
    ai_client.post("/models/provider", json={"provider": "openai"})
    assert app_state.get_preference("llm_fallback_endpoints") == ["http://127.0.0.1:8080/v1"]
    ai_client.post("/models/provider", json={"provider": "openai", "fallback_endpoints": []})
    assert app_state.get_preference("llm_fallback_endpoints") == []


def test_a_fallback_the_lock_refuses_is_not_saved(ai_client, app_state):
    response = ai_client.post(
        "/models/provider",
        json={"provider": "openai", "fallback_endpoints": ["http://169.254.169.254/v1"]},
    )
    assert response.status_code == 400
    assert app_state.get_preference("llm_fallback_endpoints") == []


def test_a_hand_edited_fallback_the_lock_refuses_is_dropped_at_build(app_state):
    from tessellate.ai import wiring

    app_state.set_preference("llm_provider", "openai")
    app_state.set_preference("llm_fallback_endpoints", ["http://169.254.169.254/v1", "http://127.0.0.1:8080/v1"])
    assert wiring.build_llm_client(app_state).fallback_urls == ["http://127.0.0.1:8080/v1"]
