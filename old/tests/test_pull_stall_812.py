"""Source text: one test reads the card line from the JS, the rest run the real
download loop. A download gone quiet can still be stopped, and says it is quiet
(L-chat-812, L-chat-813)."""

import threading
import time

from tessellate.ai import model_manager, ollama_pull
from tessellate.ai.ollama_client import OllamaClient


class _Silent:
    """A response whose body sends one progress line and then never again."""

    def __init__(self):
        self.closed = threading.Event()

    def raise_for_status(self):
        pass

    def iter_lines(self):
        yield b'{"status": "pulling", "total": 100, "completed": 3}'
        self.closed.wait(30)  # the dead socket: only close() frees it
        raise OSError("closed")

    def close(self):
        self.closed.set()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def test_stop_ends_a_download_that_sends_nothing(monkeypatch):
    silent = _Silent()
    monkeypatch.setattr(ollama_pull, "PULL_BEAT", 0.05)
    monkeypatch.setattr(ollama_pull.requests, "post", lambda *a, **k: silent)
    job = model_manager.Job(kind="pull", name="phi3:mini")
    worker = threading.Thread(target=model_manager._run_pull, args=(OllamaClient("http://x"), "phi3:mini", job))
    worker.start()
    time.sleep(1.3)  # one whole quiet second
    assert job.done == 3 and job.idle >= 1  # the row says it has gone quiet
    job.cancel_requested = True
    worker.join(3)
    assert not worker.is_alive()
    assert job.status == "cancelled"
    assert silent.closed.is_set()  # the connection is dropped, not left open
    assert "idle" in job.as_dict()


class _TornDown(_Silent):
    """What `requests` does when the body is closed under a read: urllib3's file is already None (seen on Ollama 0.40)."""

    def iter_lines(self):
        yield b'{"status": "pulling", "total": 100, "completed": 3}'
        self.closed.wait(30)
        raise AttributeError("'NoneType' object has no attribute 'read'")


def test_stop_leaves_no_traceback_from_the_reader(monkeypatch):
    torn, seen = _TornDown(), []
    monkeypatch.setattr(ollama_pull.requests, "post", lambda *a, **k: torn)
    monkeypatch.setattr(threading, "excepthook", lambda args: seen.append(args.exc_value))
    lines = OllamaClient("http://x").pull("phi3:mini")
    assert next(lines)["completed"] == 3
    lines.close()
    for thread in threading.enumerate():
        if "pull-reader" in thread.name:
            thread.join(3)
    assert not seen


def test_a_quiet_download_says_so_on_its_card():
    from tests._app_js import frontend_text

    text = frontend_text("js/settings-models.js")
    assert "pull.idle >= 30" in text and "nothing received for" in text
