"""Source text: one test reads the Settings picker's markup and script, since the
disabled address field is drawn by the browser. The rest drive the built-in
model runner (L-chat-873): helper dialect, supervisor, client, wiring, rows.

The child is `scratchpad/fake_llama_helper.py` (the real helper's HTTP dialect,
a canned engine, a real loopback port), so llama.cpp is never imported here.
"""

from __future__ import annotations

import io
import json
import sys
import threading
from pathlib import Path

import pytest
import requests

from tessellate.ai import llama_client, llama_helper, llama_process
from tessellate.core import extras, extras_model

ROOT = Path(__file__).resolve().parents[1]
FAKE = str(ROOT / "scratchpad" / "fake_llama_helper.py")


def _echo(arguments: dict, stream: bool):  # noqa: ANN202
    text = "hi " + arguments["messages"][-1]["content"]
    if stream:
        return iter([{"choices": [{"delta": {"content": text}}]}])
    return {"choices": [{"message": {"role": "assistant", "content": text}}]}


@pytest.fixture()
def served():
    out = io.StringIO()
    server = llama_helper.serve(_echo, "tiny", 0, out)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{int(out.getvalue())}"
    server.shutdown()


def test_helper_speaks_the_openai_dialect(served):
    assert requests.get(f"{served}/", timeout=5).status_code == 200
    assert requests.get(f"{served}/v1/models", timeout=5).json()["data"][0]["id"] == "tiny"
    plain = requests.post(f"{served}/v1/chat/completions", json={"messages": [{"role": "user", "content": "x"}], "junk": 1}, timeout=5)
    assert plain.json()["choices"][0]["message"]["content"] == "hi x"
    assert plain.json()["model"] == "tiny"
    stream = requests.post(f"{served}/v1/chat/completions", json={"messages": [{"role": "user", "content": "y"}], "stream": True}, timeout=5)
    events = [line for line in stream.text.splitlines() if line.startswith("data: ")]
    assert events[-1] == "data: [DONE]"
    first = json.loads(events[0][6:])
    assert first["choices"][0]["delta"]["content"] == "hi y" and first["model"] == "tiny"
    bad = requests.post(f"{served}/v1/chat/completions", data="nope", timeout=5)
    assert bad.status_code == 400


def test_helper_passes_only_known_fields():
    assert llama_helper._arguments({"messages": [], "temperature": 0.1, "model": "x", "top_p": None}) == {"messages": [], "temperature": 0.1}


@pytest.fixture()
def runner(monkeypatch, tmp_path):
    """Both rows 'installed', the fake child in place of the helper."""
    model = tmp_path / extras_model.LOCAL_MODEL_FILE
    model.write_bytes(b"x")
    monkeypatch.setattr(llama_process, "installed", lambda: True)
    monkeypatch.setattr(llama_process, "model_path", lambda: model)
    monkeypatch.setattr(llama_process, "_log_path", lambda: tmp_path / "logs" / "llama-helper.log")
    flags: list[str] = []
    monkeypatch.setattr(llama_process, "_command", lambda m: [sys.executable, FAKE, "--port", str(llama_process.port()), *flags])
    llama_process.reset_for_tests()
    yield flags
    llama_process.reset_for_tests()


def test_supervisor_starts_lazily_and_stops(runner):
    assert not llama_process.running()
    url = llama_process.ensure_started()
    assert llama_process.running() and url == llama_process.base_url()
    #: The address is the child's own port, kept for the app run.
    assert llama_process._port == llama_process.port()
    llama_process.stop()
    assert not llama_process.running()


def test_supervisor_gives_a_sentence_when_the_child_dies(runner, monkeypatch):
    runner.append("--exit-now")
    monkeypatch.setattr(llama_process, "START_TIMEOUT", 5.0)
    with pytest.raises(llama_process.HelperError, match="didn't start"):
        llama_process.ensure_started()


def test_not_installed_is_said_plainly(monkeypatch):
    monkeypatch.setattr(llama_process, "installed", lambda: False)
    monkeypatch.setattr(llama_process, "model_path", lambda: None)
    with pytest.raises(llama_process.HelperError, match="Settings, Packages"):
        llama_process.ensure_started()
    client = llama_client.BuiltinLlamaClient()
    assert not client.is_running()
    assert llama_process.unready_hint() == llama_process.NOT_INSTALLED_HINT


def test_client_lists_without_starting_and_answers_through_the_child(runner):
    client = llama_client.BuiltinLlamaClient()
    assert client.is_running()
    assert [m["name"] for m in client.list_models()] == [llama_process.model_name()]
    assert not llama_process.running()
    reply = client.chat("fake-model", [{"role": "user", "content": "ping"}])
    assert "echo: ping" in json.dumps(reply)
    assert llama_process.running()


def test_wiring_and_provider_route(ai_client, monkeypatch):
    monkeypatch.setattr(llama_process, "installed", lambda: False)
    made = ai_client.post("/models/provider", json={"provider": "builtin", "base_url": "http://example.com/v1"})
    assert made.status_code == 200, made.text
    status = ai_client.get("/models/status").json()
    assert status["provider"] == "builtin"
    from tessellate.core import deps

    assert isinstance(deps.get_ollama(), llama_client.BuiltinLlamaClient)
    reset = ai_client.post("/models/provider", json={"provider": "ollama", "base_url": ""})
    assert reset.status_code == 200


def test_packages_rows_and_bundle():
    engine, model = (extras.EXTRAS_BY_ID[i] for i in extras.LOCALLLM_IDS)
    assert not engine.unavailable
    assert model.kind == "download" and model.version == extras_model.LOCAL_MODEL_VERSION
    (download,) = model.downloads
    assert "/resolve/9217f5db" in download.url and download.size == 491400032
    assert download.members == (("", extras_model.LOCAL_MODEL_FILE),)
    assert extras.BUNDLES_BY_ID["builtinmodel"].extras == extras.LOCALLLM_IDS


def test_settings_offers_built_in():
    """Source text: the backend picker lists Built-in and turns the address off for it."""
    html = (ROOT / "frontend" / "surfaces" / "settings.html").read_text(encoding="utf-8")
    assert '<option value="builtin">' in html
    js = (ROOT / "frontend" / "js" / "settings-late.js").read_text(encoding="utf-8")
    assert "function backendUrlFollows" in js and 'provider === "builtin"' in js


def test_a_call_written_as_text_is_lifted():
    """Measured on Qwen2.5 0.5B under llama-cpp-python 0.3.38: the call comes back as text, braces doubled."""
    message = {"role": "assistant", "content": '<tool_call>\n{{"name": "search_notes", "arguments": {"query": "tomatoes"}}}\n</tool_call>'}
    lifted = llama_helper.lift_tool_calls(message)
    assert lifted["content"] is None
    (call,) = lifted["tool_calls"]
    assert call["function"] == {"name": "search_notes", "arguments": '{"query": "tomatoes"}'}
    plain = {"role": "assistant", "content": "No call here, <tool_call>not json</tool_call>"}
    assert llama_helper.lift_tool_calls(plain) is plain


def test_a_streamed_tool_turn_arrives_as_one_chunk():
    def calls(arguments: dict, stream: bool):  # noqa: ANN202
        assert not stream  # a tool turn is answered whole
        return {"choices": [{"message": {"role": "assistant", "content": '<tool_call>{"name": "pin", "arguments": {}}</tool_call>'}}]}

    out = io.StringIO()
    server = llama_helper.serve(calls, "tiny", 0, out)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        body = {"messages": [{"role": "user", "content": "x"}], "tools": [{"type": "function"}], "stream": True}
        reply = requests.post(f"http://127.0.0.1:{int(out.getvalue())}/v1/chat/completions", json=body, timeout=5)
        events = [line[6:] for line in reply.text.splitlines() if line.startswith("data: ")]
        assert events[-1] == "[DONE]"
        choice = json.loads(events[0])["choices"][0]
        assert choice["finish_reason"] == "tool_calls"
        assert choice["delta"]["tool_calls"][0]["index"] == 0
        assert choice["delta"]["tool_calls"][0]["function"]["name"] == "pin"
    finally:
        server.shutdown()
