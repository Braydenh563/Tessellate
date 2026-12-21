"""A model download's reader thread is a listed Job on `core/jobs.py` (L-general-722).

It was a bare `threading.Thread`: nothing could list it or ask it to stop at quit. Now `jobs.thread` seats it
(`jobs.threads()`), with Stop wired to the download's own stop flag, and it leaves the list when it ends."""

from __future__ import annotations

import threading
import time

from tessellate.ai import ollama_pull
from tessellate.core import jobs


class _Silent:
    def __init__(self):
        self.closed = threading.Event()

    def raise_for_status(self):
        pass

    def iter_lines(self):
        yield b'{"status": "pulling", "total": 10, "completed": 1}'
        self.closed.wait(10)
        raise OSError("closed")

    def close(self):
        self.closed.set()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def _listed() -> list[dict]:
    return [row for row in jobs.threads() if row["name"] == "pull-reader"]


def test_the_reader_is_listed_and_stoppable_while_it_runs_and_gone_after(monkeypatch):
    silent = _Silent()
    monkeypatch.setattr(ollama_pull, "PULL_BEAT", 0.05)
    monkeypatch.setattr(ollama_pull.requests, "post", lambda *a, **k: silent)
    stream = ollama_pull.stream("http://x", "phi3:mini")
    assert next(stream)["completed"] == 1
    rows = _listed()
    assert len(rows) == 1 and rows[0]["stoppable"]
    stream.close()  # the caller's Stop: closes the connection and sets the flag
    assert silent.closed.is_set()
    for _ in range(40):
        if not _listed():
            break
        time.sleep(0.05)
    assert _listed() == []
