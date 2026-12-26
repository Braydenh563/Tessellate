"""Source text: one test reads the Settings picker's markup and script, since the
disabled address field is drawn by the browser. The rest drive the built-in
model runner (L-chat-873): helper dialect, supervisor, client, wiring, rows.

The child is `tests/_fake_llama_helper.py` (the real helper's HTTP dialect,
a canned engine, a real loopback port), so llama.cpp is never imported here.
"""

from __future__ import annotations

import re
import io
import json
import os
import socket
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
import requests

from tessellate.ai import llama_client, llama_helper, llama_process
from tessellate.core import egress, extras, extras_bundles, extras_model
from tests import _js_run

ROOT = Path(__file__).resolve().parents[1]
FAKE = str(ROOT / "tests" / "_fake_llama_helper.py")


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
    monkeypatch.setattr(llama_process, "_command", lambda m: [sys.executable, FAKE, *flags])
    llama_process.reset_for_tests()
    yield flags
    llama_process.reset_for_tests()


def test_supervisor_starts_lazily_and_stops(runner):
    assert not llama_process.running()
    url = llama_process.ensure_started()
    assert llama_process.running() and url == llama_process.base_url()
    assert llama_process._port and llama_process.key()
    llama_process.stop()
    assert not llama_process.running()


def test_supervisor_gives_a_sentence_when_the_child_dies(runner, monkeypatch):
    runner.append("--exit-now")
    monkeypatch.setattr(llama_process, "START_TIMEOUT", 5.0)
    with pytest.raises(llama_process.HelperError, match="didn't start"):
        llama_process.ensure_started()


def test_why_the_child_died_is_in_the_app_s_own_logs(runner, monkeypatch, caplog):
    """On a computer its engine was not built for it died in 0.3 s and Logs said only that it did not start (L-chat-8450)."""
    monkeypatch.setattr(llama_process, "_command", lambda m: [sys.executable, "-c", "import sys; sys.exit('no such instruction')"])
    with caplog.at_level("WARNING", "tessellate.llama"), pytest.raises(llama_process.HelperError):
        llama_process.ensure_started()
    assert "ended with code 1" in caplog.text and "no such instruction" in caplog.text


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
    assert made.json()["unreachable_hint"] == llama_process.NOT_INSTALLED_HINT
    status = ai_client.get("/models/status").json()
    assert status["provider"] == "builtin"
    from tessellate.core import deps

    assert isinstance(deps.get_ollama(), llama_client.BuiltinLlamaClient)
    reset = ai_client.post("/models/provider", json={"provider": "ollama", "base_url": ""})
    assert reset.status_code == 200


def test_packages_rows_and_bundle():
    engine, model = (extras.EXTRAS_BY_ID[i] for i in extras_bundles.LOCALLLM_IDS)
    assert not engine.unavailable
    assert model.kind == "download" and model.version == extras_model.LOCAL_MODEL_VERSION
    (download,) = model.downloads
    assert "/resolve/9217f5db" in download.url and download.size == 491400032
    assert download.members == (("", extras_model.LOCAL_MODEL_FILE),)
    assert extras.BUNDLES_BY_ID["builtinmodel"].extras == extras_bundles.LOCALLLM_IDS


def test_settings_offers_built_in():
    """Source text: the backend picker lists Built-in and turns the address off for it."""
    html = (ROOT / "frontend" / "surfaces" / "settings.html").read_text(encoding="utf-8")
    assert '<option value="builtin">' in html
    js = (ROOT / "frontend" / "js" / "status-panels.js").read_text(encoding="utf-8")
    assert 'select.value === "builtin"' in js  # the address is off for Built-in (merged into renderBackendPicker)


def test_connect_says_a_whole_sentence_for_built_in():
    """Built-in has no address: Connect said "Connected to : 1 model available." and the undo line "now builtin"."""
    source = "\n".join(_js_run.function("settings-controls.js", name) for name in ("backendAnswer", "backendChanged"))
    stands = """const nounCount = (n, w) => `${n} ${w}s`;
    const $ = () => ({querySelector: (q) => ({textContent: /builtin/.test(q) ? "Built-in (the app runs a small model)" : "Ollama"})});"""
    assert _js_run.run(source, stands, """return [
        backendAnswer({provider: "builtin", base_url: "", reachable: true, installed_models: [1]}),
        backendAnswer({provider: "builtin", base_url: "", reachable: false, unreachable_hint: "Install it."}),
        backendAnswer({provider: "ollama", base_url: "http://x", reachable: true, installed_models: [1, 2]}),
        backendChanged("builtin", ""), backendChanged("ollama", "")];""") == [
        "ph:plugs-connected Connected to the built-in model.",
        "ph:plugs Saved. Install it.",
        "ph:plugs-connected Connected to http://x: 2 models available.",
        "The model server is now Built-in.",
        "The model server is now Ollama at its default address.",
    ]


def test_a_call_written_as_text_is_lifted():
    """Measured on Qwen2.5 0.5B under llama-cpp-python 0.3.38: the call comes back as text, braces doubled."""
    message = {"role": "assistant", "content": '<tool_call>\n{{"name": "search_notes", "arguments": {"query": "tomatoes"}}}\n</tool_call>'}
    lifted = llama_helper.lift_tool_calls(message)
    assert lifted["content"] is None
    (call,) = lifted["tool_calls"]
    assert call["function"] == {"name": "search_notes", "arguments": '{"query": "tomatoes"}'}
    plain = {"role": "assistant", "content": "No call here, <tool_call>not json</tool_call>"}
    assert llama_helper.lift_tool_calls(plain) is plain


def _events(url: str, body: dict) -> list[dict]:
    reply = requests.post(f"{url}/v1/chat/completions", json=body, timeout=5)
    lines = [line[6:] for line in reply.text.splitlines() if line.startswith("data: ")]
    return [json.loads(line) for line in lines if line != "[DONE]"]


def _serving(complete):  # noqa: ANN001, ANN202
    out = io.StringIO()
    server = llama_helper.serve(complete, "tiny", 0, out)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{int(out.getvalue())}"


def _pieces(*parts: str):  # noqa: ANN202
    def complete(arguments: dict, stream: bool):  # noqa: ANN202
        assert stream
        return iter([{"choices": [{"delta": {"content": part}}]} for part in parts])

    return complete


TOOLS = {"messages": [{"role": "user", "content": "x"}], "tools": [{"type": "function"}], "stream": True}


def test_a_streamed_tool_turn_sends_words_at_once_and_lifts_the_call():
    server, url = _serving(_pieces("Looking ", "now <to", "ol_call>{\"name\": \"pin\", ", "\"arguments\": {}}</tool_call>"))
    try:
        choices = [event["choices"][0] for event in _events(url, TOOLS)]
    finally:
        server.shutdown()
    words = [c["delta"]["content"] for c in choices if c["delta"].get("content")]
    assert words == ["Looking ", "now "]  # the tag never shows, even split across tokens
    assert choices[-1]["finish_reason"] == "tool_calls"
    (call,) = choices[-1]["delta"]["tool_calls"]
    assert call["index"] == 0 and call["function"]["name"] == "pin"


def test_a_plain_answer_in_a_tool_turn_keeps_every_character():
    server, url = _serving(_pieces("a <", " b <tool"))
    try:
        choices = [event["choices"][0] for event in _events(url, TOOLS)]
    finally:
        server.shutdown()
    assert "".join(c["delta"].get("content") or "" for c in choices) == "a < b <tool"
    assert choices[-1]["finish_reason"] == "stop"


def test_stop_ends_the_generation():
    closed = threading.Event()

    def complete(arguments: dict, stream: bool):  # noqa: ANN202
        def endless():
            try:
                while True:
                    yield {"choices": [{"delta": {"content": "word " * 200}}]}
            finally:
                closed.set()

        return endless()

    server, url = _serving(complete)
    try:
        reply = requests.post(f"{url}/v1/chat/completions", json={**TOOLS, "tools": None}, stream=True, timeout=5)
        next(reply.iter_lines())
        reply.close()
        assert closed.wait(5), "the model kept generating after the reader left"
    finally:
        server.shutdown()


def test_an_engine_error_mid_stream_is_said():
    def complete(arguments: dict, stream: bool):  # noqa: ANN202
        raise ValueError("too long")

    server, url = _serving(complete)
    try:
        (event,) = _events(url, {**TOOLS, "tools": None})
    finally:
        server.shutdown()
    assert "too long" in event["error"]["message"]


def test_the_child_refuses_a_request_without_the_secret(runner):
    url = llama_process.ensure_started()
    session = requests.Session()
    session.trust_env = False
    assert session.get(f"{url}/models", timeout=5).status_code == 401
    body = {"messages": [{"role": "user", "content": "x"}]}
    assert session.post(f"{url}/chat/completions", json=body, timeout=5).status_code == 401
    good = {"Authorization": f"Bearer {llama_process.key()}"}
    assert session.get(f"{url}/models", headers=good, timeout=5).status_code == 200


def test_a_new_start_has_a_new_secret_and_the_client_follows(runner):
    client = llama_client.BuiltinLlamaClient()
    client.chat("fake-model", [{"role": "user", "content": "one"}])
    first = llama_process.key()
    llama_process.stop()
    assert "echo: two" in json.dumps(client.chat("fake-model", [{"role": "user", "content": "two"}]))
    assert llama_process.key() != first


def test_a_crash_mid_answer_is_not_a_short_answer_and_the_next_ask_restarts(runner):
    client = llama_client.BuiltinLlamaClient()
    with pytest.raises(llama_client.OllamaError, match="mid-answer"):
        list(client.chat_stream("fake-model", [{"role": "user", "content": "die"}]))
    assert "echo: again" in json.dumps(client.chat("fake-model", [{"role": "user", "content": "again"}]))


def test_two_asks_at_once_start_one_child(runner):
    client, said = llama_client.BuiltinLlamaClient(), []
    asks = [threading.Thread(target=lambda n=n: said.append(client.chat("fake-model", [{"role": "user", "content": f"ask{n}"}]))) for n in (1, 2)]
    for ask in asks:
        ask.start()
    for ask in asks:
        ask.join(20)
    assert sorted(reply["content"] for reply in said) == ["echo: ask1", "echo: ask2"]


def test_low_memory_is_said_and_nothing_starts(runner, monkeypatch):
    monkeypatch.setattr(llama_process.hardware, "free_memory_gb", lambda: 0.3)
    with pytest.raises(llama_process.HelperError, match="free memory"):
        llama_process.ensure_started()
    assert not llama_process.running() and not llama_process.gave_up()


def test_the_packaged_app_runs_the_helper_itself(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    command = llama_process._command(tmp_path / "m.gguf")
    assert command[:2] == [sys.executable, "llama-helper"]


def test_the_engine_installs_from_prebuilt_wheels_held_to_the_lock():
    engine = extras.EXTRAS_BY_ID["localllm"]
    lock = extras._lock_path(engine).read_text(encoding="utf-8")
    blocks = {line: rest.split("# via")[0] for line, rest in re.findall(r"^(llama-cpp-python==[^\\\n]*?) \\\n((?:[ \t]+[^\n]*\n)*)", lock, re.M)}
    assert len(blocks) == len(engine.lock_pins) == 2
    for pin, digests in engine.lock_pins:
        assert digests and all(digest in blocks[pin] for digest in digests)
    assert "--prefer-binary" in engine.pip_args and engine.pip_args[0] == "--extra-index-url"


def test_each_computer_takes_one_version_and_never_the_broken_mac_wheel():
    """0.3.36's Mac wheel is damaged where it is published: it matches its hash and does not unpack."""
    from packaging.requirements import Requirement

    pins = [Requirement(pin) for pin, _digests in extras.EXTRAS_BY_ID["localllm"].lock_pins]
    taken = {
        system: [str(pin.specifier) for pin in pins if pin.marker.evaluate({"sys_platform": system})]
        for system in ("darwin", "win32", "linux")
    }
    assert taken == {"darwin": ["==0.3.38"], "win32": ["==0.3.36"], "linux": ["==0.3.36"]}
    lock = extras._lock_path(extras.EXTRAS_BY_ID["localllm"]).read_text(encoding="utf-8")
    assert "1bec5e1d9fc7c4919aaece647bbd3e1a7f36ac8fd2714c8cda7e6991a544557b" not in lock


def test_the_reason_the_model_could_not_answer_reaches_the_person():
    from tessellate.ai import model_errors
    from tessellate.ai.provider import SaidError
    from tessellate.api import chat_degrade

    error = SaidError(llama_process.LOW_MEMORY_HINT)
    assert model_errors.plain(error) == llama_process.LOW_MEMORY_HINT
    said = next(chat_degrade.fallback_events({"fallback_text": "Notes."}, None, {}, False, why=error.line))
    assert llama_process.LOW_MEMORY_HINT in said["delta"] and "from your notes" in said["delta"]
    died = [{"type": "answer", "delta": "x", "offline": True, "why": error.line}]
    events = list(chat_degrade.agent_or_notes(iter(died), lambda: iter([])))
    assert llama_process.LOW_MEMORY_HINT in events[-1]["delta"]


def test_the_health_check_and_the_privacy_receipt_name_no_address():
    from tessellate.api.routes_privacy import _model_server
    from tessellate.core import doctor

    class Up:
        base_url = "http://127.0.0.1:0/v1"
        is_running = staticmethod(lambda: True)
        list_models = staticmethod(lambda: ["m"])

    row = doctor.model_row("builtin", Up())
    assert "runs inside the app" in str(row) and "127.0.0.1" not in str(row)

    class Config:
        ollama_url = "http://localhost:11434"
        get_preference = staticmethod(lambda key, default=None: "builtin" if key == "llm_provider" else default)

    assert _model_server(Config())["port"] is None  # not Ollama's 11434


@pytest.fixture()
def proxy(monkeypatch):
    """An environment that names a proxy and exempts nothing; yields what the proxy was asked for."""
    asked: list[str] = []

    class Proxy(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802
            asked.append(self.path)
            self.send_response(502)
            self.send_header("Content-Length", "0")
            self.end_headers()

        do_GET = do_POST  # noqa: N815

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Proxy)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    for name in ("http_proxy", "HTTP_PROXY"):
        monkeypatch.setenv(name, f"http://127.0.0.1:{server.server_port}")
    for name in ("no_proxy", "NO_PROXY"):
        monkeypatch.delenv(name, raising=False)
    yield asked
    server.shutdown()
    server.server_close()


def test_a_proxy_in_the_environment_never_carries_the_notes(runner, proxy):
    reply = llama_client.BuiltinLlamaClient().chat("fake-model", [{"role": "user", "content": "ping"}])
    assert "echo: ping" in json.dumps(reply)
    #: By the child's address: another test's client may still be asking for its own server.
    assert not [url for url in proxy if url.startswith(llama_process.base_url())]


def test_other_model_servers_on_this_computer_are_asked_straight_too(served, proxy, monkeypatch):
    monkeypatch.setenv("no_proxy", "corp.example")
    egress.loopback_direct()
    assert requests.get(served + "/v1/models", timeout=5).status_code == 200
    assert not [url for url in proxy if url.startswith(served)]
    assert os.environ["no_proxy"].startswith("corp.example,")
    #: The app's own start does it, before anything opens a connection.
    monkeypatch.delenv("no_proxy")
    monkeypatch.delenv("NO_PROXY")
    egress.install()
    assert "127.0.0.1" in os.environ["no_proxy"]


def test_no_proxy_is_left_alone_when_no_proxy_is_named(monkeypatch):
    for name in ("http_proxy", "HTTP_PROXY", "all_proxy", "ALL_PROXY", "no_proxy", "NO_PROXY"):
        monkeypatch.delenv(name, raising=False)
    egress.loopback_direct()
    assert "no_proxy" not in os.environ and "NO_PROXY" not in os.environ


def test_the_helper_will_not_start_without_the_secret(monkeypatch, tmp_path, capsys):
    monkeypatch.delenv(llama_helper.KEY_ENV, raising=False)
    monkeypatch.setattr(llama_helper, "engine", lambda *a: pytest.fail("the model was loaded"))
    model = tmp_path / "m.gguf"
    model.write_bytes(b"x")
    assert llama_helper.main(["--model", str(model)]) == 2
    assert llama_helper.KEY_ENV in capsys.readouterr().err


@pytest.mark.parametrize("length", ["-1", "abc", "\u00b2"])
def test_a_length_that_is_not_a_number_is_answered_not_waited_on(length):
    key = "s3cret"
    server = llama_helper.serve(_echo, "tiny", 0, io.StringIO(), key=key)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        for secret, status in (("wrong", b"401"), (key, b"400")):
            with socket.create_connection(server.server_address, timeout=3) as sock:
                sock.sendall(
                    f"POST /v1/chat/completions HTTP/1.1\r\nHost: x\r\nAuthorization: Bearer {secret}\r\n"
                    f"Content-Length: {length}\r\n\r\n".encode("latin-1")
                )
                assert status in sock.recv(64)
    finally:
        server.shutdown()
        server.server_close()
