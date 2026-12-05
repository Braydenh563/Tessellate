"""INBOX 1848 b, d (hub, 2026-11-30): the owner closed Ollama while it warmed
a model. A refused connection is reported as "not running", never as a
timeout or a raw connection error, on the first call as on the ones after it
(the client's down mark). And the dashboard's `?refine=1` request does not
hold on the model: it waits the dashboard's existing `GREETING_WAIT` and
answers with the engine's lines, taking a late rewording on the next ask."""

from __future__ import annotations

import threading

import pytest

from tessellate.ai import ollama_client
from tessellate.ai.provider_http import RefusedError


@pytest.fixture()
def refused(monkeypatch, app_state):  # app_state: the call is ledgered
    def post(*args, **kwargs):  # noqa: ANN002, ANN003
        raise RefusedError("[WinError 10061] No connection could be made")

    monkeypatch.setattr(ollama_client.requests, "post", post)
    ollama_client._down_until.clear()
    yield
    ollama_client._down_until.clear()


def test_a_refused_chat_says_ollama_is_not_running(refused) -> None:
    client = ollama_client.OllamaClient()
    for _ in range(2):  # the first call, then the down mark
        with pytest.raises(ollama_client.OllamaError) as caught:
            client.chat("some-model", [{"role": "user", "content": "hi"}])
        message = str(caught.value)
        assert "not running" in message
        assert "timed out" not in message.lower() and "WinError" not in message


def test_a_refused_embed_says_ollama_is_not_running(refused) -> None:
    with pytest.raises(ollama_client.OllamaError, match="not running"):
        ollama_client.OllamaClient().embed("some-model", "hi")


LINE = {"part": "due", "kind": "count", "text": "One reminder is due today and 2 are overdue.", "counts": [1, 2], "links": ["One reminder"]}


def test_refine_does_not_hold_the_request_on_a_slow_model(client, monkeypatch) -> None:
    from tessellate.api import chat_turn, routes_insights
    from tessellate.ai import day_digest

    monkeypatch.setattr(chat_turn, "model_may_run", lambda: True)
    monkeypatch.setattr(day_digest, "compose", lambda session, now: {"lines": [dict(LINE)], "empty": ""})
    release = threading.Event()

    class _Slow:
        def chat(self, model, messages, **kw):  # noqa: ANN001, ANN003
            release.wait(10)
            return {"content": "Today One reminder is due and 2 are overdue."}

    monkeypatch.setattr(routes_insights.deps, "get_ollama", lambda: _Slow())
    routes_insights._REFINE_FLIGHT.clear()
    first = client.get("/insights/day", params={"refine": "1"}).json()
    assert first["lines"][0]["text"] == LINE["text"], "the engine's line, not a wait"
    release.set()
    routes_insights._REFINE_FLIGHT[next(iter(routes_insights._REFINE_FLIGHT))].result(5)
    later = client.get("/insights/day", params={"refine": "1"}).json()
    assert later["lines"][0]["text"].startswith("Today One reminder")
    routes_insights._REFINE_FLIGHT.clear()
