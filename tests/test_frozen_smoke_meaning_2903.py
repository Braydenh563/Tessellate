"""Source text: the workflow that runs the smoke is a file only GitHub executes.

The frozen smoke's meaning-search check (LEDGER 2900), against canned answers:
the real one runs on the built app with no network (release.yml, package-check.yml)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


class Server:
    """Answers what the app would; `calls` is what was asked, in order."""

    def __init__(self, smoke, *, bundled=True, indexed=True, best=0):  # noqa: ANN001
        self.smoke, self.bundled, self.indexed, self.best = smoke, bundled, indexed, best
        self.notes: list[str] = []
        self.calls: list[tuple[str, str, dict | None]] = []

    def __call__(self, base, path, *, method="GET", body=None, token="", timeout=60):  # noqa: ANN001
        self.calls.append((method, path, body))
        reply: object = {}
        if path == "/extras":
            reply = {"extras": [{"id": name, "bundled": self.bundled, "installed": True} for name in ("semantic", "vad", "vad-model")]}
        elif path == "/entries" and method == "POST":
            self.notes.append(body["content"])
            reply = {"id": len(self.notes)}
        elif path == "/models/status":
            reply = {"embedding_ready": self.indexed, "embedding_coverage": {"indexed": len(self.notes) if self.indexed else 0, "total": len(self.notes)}, "embedding_error": "why it stopped"}
        elif path.startswith("/entries?semantic=true"):
            reply = [{"content": self.notes[self.best]}]
        return self.smoke.Reply(200, {}, json.dumps(reply).encode())


@pytest.fixture()
def smoke(monkeypatch):
    spec = importlib.util.spec_from_file_location("frozen_smoke", ROOT / "packaging" / "frozen_smoke.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    now = [0.0]
    monkeypatch.setattr(module.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(module.time, "sleep", lambda seconds: now.__setitem__(0, now[0] + seconds))
    return module


def _run(smoke, monkeypatch, server):  # noqa: ANN001, ANN202
    monkeypatch.setattr(smoke, "request", server)
    failures: list[str] = []
    smoke.check_meaning("http://x", "token", failures.append)
    return failures


def test_it_asks_with_the_lock_on_and_takes_the_lock_off_after(smoke, monkeypatch):
    server = Server(smoke)
    assert _run(smoke, monkeypatch, server) == []
    lock = [(i, body["offline_lock"]) for i, (_, path, body) in enumerate(server.calls) if path == "/preferences"]
    writes = [i for i, (method, path, _) in enumerate(server.calls) if path == "/entries" and method == "POST"]
    assert [on for _, on in lock] == [True, False]
    assert lock[0][0] < min(writes) and lock[1][0] == len(server.calls) - 1


def test_the_question_shares_no_word_with_the_note_it_must_find(smoke):
    asked = set(smoke.MEANING_QUESTION.lower().split())
    assert not asked & set(smoke.MEANING_NOTES[0].lower().replace(".", "").split())


@pytest.mark.parametrize(
    ("server", "said"),
    [
        ({"bundled": False}, "did not come with the app"),
        ({"indexed": False}, "why it stopped"),
        ({"best": 1}, "best match"),
    ],
)
def test_each_way_it_can_be_wrong_is_a_failure(smoke, monkeypatch, server, said):
    failures = _run(smoke, monkeypatch, Server(smoke, **server))
    assert failures and said in " ".join(failures)


def test_the_release_runs_it_on_both_builds():
    text = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    assert text.count("python packaging/frozen_smoke.py --base") == 2
    assert text.count("python packaging/frozen_smoke.py --bundle dist/Tessellate") == 2
    assert "unshare" in text, "the Linux build is smoked with no network at all"
