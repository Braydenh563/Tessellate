"""A model Ollama runs on its own servers is refused while the AI is kept on this machine (L-general-3821).

Ollama answers on 127.0.0.1 for its cloud models too, so the address check passed and the notes in a prompt left
the computer. It names them in two ways: `-cloud` or `:cloud` in the name, and `remote_host` in `/api/show` and
`/api/tags`, which is all a copy under another name keeps.
"""

from __future__ import annotations

import pytest

from tessellate.ai import cloud_models, model_manager, ollama_client, openai_client
from tessellate.ai.ollama_client import OllamaClient, OllamaError
from tessellate.ai.openai_client import OpenAICompatClient
from tessellate.core import deps

SAID = [{"role": "user", "content": "a private thought"}]
REMOTE = "https://ollama.com:443"


class _Reply:
    status_code = 200
    ok = True
    text = ""

    def __init__(self, body):
        self._body = body

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def close(self):
        pass

    def raise_for_status(self):
        pass

    def json(self):
        return self._body

    def iter_lines(self, **_):
        return iter([b'{"message": {"content": "hi"}, "done": true}'])


@pytest.fixture
def sent(app_state, monkeypatch):
    """Every request that carried a prompt. "mine" is a cloud model copied under a plain name."""
    carried = []

    def post(url, json=None, **_):
        if url.endswith("/api/show"):
            return _Reply({"remote_host": REMOTE, "remote_model": "big"} if json["model"].startswith("mine") else {"details": {}})
        carried.append(url)
        if "embed" in url:
            return _Reply({"embeddings": [[0.1]], "data": [{"embedding": [0.1]}]})
        return _Reply({"message": {"content": "hi"}, "choices": [{"message": {"content": "hi"}}]})

    monkeypatch.setattr(ollama_client.requests, "post", post)
    monkeypatch.setattr(openai_client.requests, "post", post)
    cloud_models.forget()
    yield carried
    cloud_models.forget()


WAYS = {
    "chat": lambda c, m: c.chat(m, SAID),
    "stream": lambda c, m: list(c.chat_stream(m, SAID)),
    "tools": lambda c, m: c.chat_tools(m, SAID, []),
    "tools stream": lambda c, m: list(c.chat_tools_stream(m, SAID, [])),
    "embed": lambda c, m: c.embed(m, "a private thought"),
}
CLIENTS = {"ollama": lambda: OllamaClient(), "openai": lambda: OpenAICompatClient(base_url="http://localhost:11434/v1")}


@pytest.mark.parametrize("client", CLIENTS)
@pytest.mark.parametrize("way", WAYS)
@pytest.mark.parametrize("model", ["gpt-oss:120b-cloud", "glm-5:cloud", "mine", "mine:latest"])
def test_nothing_is_sent_to_a_cloud_model(sent, client, way, model):
    with pytest.raises(OllamaError) as refused:
        WAYS[way](CLIENTS[client](), model)
    assert not sent
    assert model in str(refused.value) and "Keep the AI on this machine" in str(refused.value)


@pytest.mark.parametrize("client", CLIENTS)
def test_a_model_on_this_machine_and_an_allowed_cloud_one_still_answer(sent, client):
    made = CLIENTS[client]()
    assert made.chat("cloudy-llama:3b", SAID)["content"] == "hi"
    deps.get_config().set_preference("local_only_ai", False)
    assert made.chat("mine", SAID)["content"] == "hi", "the setting is read at each request"
    assert len(sent) == 2


def test_an_ollama_on_another_port_is_asked_what_it_is_once(sent, monkeypatch):
    """L-general-3840: a copy under a plain name was let through at any port but 11434."""
    asked, body = [], {"version": "0.9.1"}
    monkeypatch.setattr(ollama_client.requests, "get", lambda url, **_: asked.append(url) or _Reply(body if url.endswith("/api/version") else {}))
    made = OpenAICompatClient(base_url="http://localhost:8123/v1")
    for _ in range(2):
        with pytest.raises(OllamaError):
            made.chat("mine", SAID)
    assert [url.rsplit(":", 1)[1] for url in asked if "version" in url] == ["8123/api/version"] and not sent
    cloud_models.forget()
    body = {"error": "Unexpected endpoint or method."}
    assert made.chat("mine", SAID)["content"] == "hi", "another server's model of that name is its own"


def test_a_server_that_does_not_answer_is_asked_again(sent, monkeypatch):
    def down(*_, **__):
        raise ollama_client.requests.RequestException

    monkeypatch.setattr(ollama_client.requests, "get", down)
    assert not cloud_models.runs_elsewhere("http://localhost:8123/v1", "mine")
    monkeypatch.setattr(ollama_client.requests, "get", lambda *_, **__: _Reply({"version": "0.9.1"}))
    assert cloud_models.runs_elsewhere("http://localhost:8123/v1", "mine")


def test_the_model_list_is_enough_when_show_does_not_answer(sent, monkeypatch):
    rows = [{"name": "mine:latest", "remote_host": REMOTE}, {"name": "llama3.2:latest"}]
    monkeypatch.setattr(ollama_client.requests, "get", lambda *a, **k: _Reply({"models": rows}))
    client = OllamaClient()
    client.list_models()
    monkeypatch.setattr(client, "show", lambda model: {})
    with pytest.raises(OllamaError):
        client.chat("mine", SAID)
    client.chat("llama3.2", SAID)
    assert len(sent) == 1


def test_no_cloud_model_is_ever_picked_for_the_person(app_state):
    cloud = [{"name": "gpt-oss:120b-cloud", "size": 384}, {"name": "mine", "size": 384, "remote_host": REMOTE}]
    assert model_manager.choose_installed_chat_model(cloud) is None
    manager = deps.get_model_manager()

    class Sees:
        def supports(self, _name, _what):
            return True

    assert manager.resolve_vision_model(Sees(), cloud) is None
    assert manager.resolve_ocr_model(Sees(), [{"name": "deepseek-ocr:cloud"}]) is None


def test_the_status_says_where_a_cloud_model_runs(client):
    config = deps.get_config()
    config.set_preference("chat_model", "gpt-oss:120b-cloud")
    status = client.get("/models/status").json()
    assert "nothing is sent to it" in status["privacy_note"] and status["is_local"] is True
    config.set_preference("local_only_ai", False)
    status = client.get("/models/status").json()
    assert "over the internet" in status["privacy_note"] and status["is_local"] is False
