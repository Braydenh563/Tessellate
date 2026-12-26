"""Source text: one test reads the card line from the JS, the rest run the real
download loop. A download gone quiet can still be stopped, and says it is quiet
(L-chat-812, L-chat-813)."""

import threading
import time
from pathlib import Path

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


def test_a_download_counts_all_of_a_models_files(monkeypatch):
    """The lines a real Ollama 0.40 sent for smollm2:360m (2026-12-26): each file has its own total, the small ones last."""
    monkeypatch.setattr(model_manager, "_check_room", lambda *a: None)
    job, seen = model_manager.Job(kind="pull", name="smollm2:360m"), []
    for line in (
        {"digest": "sha256:7d", "total": 725_553_792},
        {"digest": "sha256:7d", "total": 725_553_792, "completed": 647_358_039},
        {"digest": "sha256:7d", "total": 725_553_792, "completed": 725_553_792},
        {"digest": "sha256:58", "total": 11_357},
        {"digest": "sha256:58", "total": 11_357, "completed": 11_357},
        {"digest": "sha256:fb", "total": 68, "completed": 68},
    ):
        model_manager._apply_pull_update(OllamaClient("http://x"), job, line)
        seen.append((job.done, job.total))
    assert seen[0] == (0, 725_553_792)
    assert all(done <= total for done, total in seen)
    assert [done for done, _ in seen] == sorted(done for done, _ in seen)
    assert seen[-1] == (725_565_217, 725_565_217)


def test_a_file_that_cannot_fit_is_asked_about_once_per_file(monkeypatch):
    asked = []
    monkeypatch.setattr(model_manager, "_check_room", lambda client, wanted: asked.append(wanted))
    job = model_manager.Job(kind="pull", name="x")
    for line in ({"digest": "a", "total": 100, "completed": 10}, {"digest": "a", "total": 100, "completed": 60}, {"digest": "b", "total": 40}):
        model_manager._apply_pull_update(OllamaClient("http://x"), job, line)
    assert asked == [90, 40]


def test_a_model_that_is_here_says_its_size():
    js = (Path(__file__).parent.parent / "frontend" / "js" / "settings-models.js").read_text(encoding="utf-8")
    cards = js[js.index("function renderCustomCards(") : js.index("async function checkCustomModel(")]
    assert "here ? `${info.title}.`" in cards and "size: modelBytes(here.size)" in cards
