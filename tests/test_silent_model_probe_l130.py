"""L130 (P7): a model server that accepts and never answers costs the first question at most the probe's own bounds
(connect 1 s plus read 1 s), then nothing for the quiet window. A real silent socket; the probe's requests are
counted and their timeouts read, not timed (L-general-70)."""

import socket
import threading

from tessellate.ai import ollama_client
from tessellate.ai.ollama_client import OllamaClient


def test_a_silent_server_is_probed_once_within_two_and_a_half_seconds(monkeypatch):
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen(5)
    held = []
    threading.Thread(target=lambda: held.append(server.accept()), daemon=True).start()
    base = f"http://127.0.0.1:{server.getsockname()[1]}"
    ollama_client._down_until.clear()
    try:
        runner = OllamaClient(base)
        asked = []
        real_get = ollama_client.requests.get
        monkeypatch.setattr(ollama_client.requests, "get", lambda url, **kw: (asked.append(kw.get("timeout")), real_get(url, **kw))[1])
        assert runner.is_running() is False
        first = list(asked)
        assert runner.is_running() is False
        second = asked[len(first):]
    finally:
        server.close()
        ollama_client._down_until.clear()
    assert first == [(ollama_client.CONNECT_TIMEOUT_SECONDS, ollama_client.PROBE_READ_SECONDS)], first
    assert second == [], second
    assert ollama_client.CONNECT_TIMEOUT_SECONDS + ollama_client.PROBE_READ_SECONDS <= 2.0
