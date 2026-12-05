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

    def accept() -> None:
        while True:
            try:
                held.append(server.accept())
            except OSError:
                return

    threading.Thread(target=accept, daemon=True).start()
    base = f"http://127.0.0.1:{server.getsockname()[1]}"
    ollama_client._down_until.clear()
    try:
        runner = OllamaClient(base)
        assert runner.is_running() is False
        remembered = ollama_client.is_quiet(base)
        assert runner.is_running() is False
        probes = len(held)
    finally:
        server.close()
        ollama_client._down_until.clear()
    # Counted, not timed: one probe reached the silent socket, then the silence was remembered.
    assert remembered is True and probes == 1, (remembered, probes)
    assert ollama_client.CONNECT_TIMEOUT_SECONDS + ollama_client.PROBE_READ_SECONDS <= 2.0
