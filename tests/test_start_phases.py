"""Source text: one test reads where the phases are set, because a whole start takes seconds.

What the start window says is the step that is running, and its bar is counted (L-general-8502)."""

from __future__ import annotations

import json
import re
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import pytest

import tessellate.__main__ as main
from tessellate.core import startup_status
from tessellate.core.database_manager import DatabaseManager

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def _as_it_was():
    phase, failure = startup_status._phase, startup_status._failure
    yield
    startup_status._phase, startup_status._failure = phase, failure


@pytest.fixture
def said(monkeypatch):
    phases: list[str] = []
    monkeypatch.setattr(startup_status, "set_phase", phases.append)
    return phases


class _Window:
    def __init__(self) -> None:
        self.calls: list[tuple[str, int | None]] = []

    def evaluate_js(self, code: str) -> None:
        words, share = re.search(r"__mmSetStatus\((\".*\"), (\w+)\)$", code).groups()
        self.calls.append((json.loads(words), json.loads(share)))


def test_the_bar_is_the_share_of_the_phases_already_behind():
    shares = [startup_status.finished(phase) for phase in startup_status.PHASES]
    assert shares == [n * 100 // len(shares) for n in range(len(shares))]
    assert startup_status.finished("Updating your notebook, change 1 of 3…") is None


def test_the_window_is_sent_the_phase_and_nothing_for_one_that_cannot_be_counted():
    window = _Window()
    main._push_status_to_window(window, startup_status.SERVICES)
    main._push_status_to_window(window, startup_status.COPYING)
    assert window.calls == [(startup_status.SERVICES, 40), (startup_status.COPYING, None)]


def test_every_phase_is_set_by_the_code_that_does_it():
    """Source text: a phase nobody sets would leave a gap in the bar, and one typed twice would drift."""
    code = "".join((ROOT / "src" / "tessellate" / p).read_text(encoding="utf-8") for p in ("__main__.py", "api/app.py"))
    order = [code.index(f"set_phase(startup_status.{name})") for name in ("LOADING", "OPENING", "SERVICES", "SEARCH", "SERVING")]
    assert order == sorted(order)


def test_changes_to_the_notebook_are_counted_one_by_one(said):
    step = startup_status.counted(2)
    step(ctx=None)
    step(ctx=None)
    assert said == ["Updating your notebook, change 1 of 2…", "Updating your notebook, change 2 of 2…"]
    startup_status.counted(0)()
    assert len(said) == 2


def test_an_older_notebook_says_its_changes_and_a_current_one_says_nothing(tmp_path, said, monkeypatch):
    # The app stamps no notebook under pytest (see DatabaseManager), and this is about the one that is stamped.
    monkeypatch.delenv("PYTEST_CURRENT_TEST")
    path = tmp_path / "memorymap.db"
    DatabaseManager(path).engine.dispose()
    del said[:]
    DatabaseManager(path).engine.dispose()
    assert said == []

    from alembic.config import Config
    from alembic.script import ScriptDirectory

    cfg = Config()
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    script = ScriptDirectory.from_config(cfg)
    head = script.get_revision(script.get_current_head())
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("UPDATE alembic_version SET version_num = ?", (head.down_revision,))
    DatabaseManager(path).engine.dispose()
    assert said == [startup_status.COPYING, "Updating your notebook, change 1 of 1…"]


def test_a_start_still_moving_is_not_called_a_failure(monkeypatch):
    """45 seconds in all used to be the limit, however much a first start after an update still had to change."""
    clock = {"now": 0.0}
    monkeypatch.setattr(main.time, "monotonic", lambda: clock["now"])
    monkeypatch.setattr(main.time, "sleep", lambda _s: clock.update(now=clock["now"] + 5))
    monkeypatch.setattr(startup_status, "get_phase", lambda: f"change {int(clock['now'] // 20)}" if clock["now"] < 200 else "stuck")
    monkeypatch.setattr(startup_status, "get_failure", lambda: None)
    import http.client

    def refuse(*_a, **_k):
        raise OSError("not up yet")

    monkeypatch.setattr(http.client.HTTPConnection, "request", refuse)
    monkeypatch.setattr("urllib.request.OpenerDirector.open", refuse)
    window = _Window()
    window.evaluate_js = lambda _code: None
    assert main._wait_for_server_with_progress(window, timeout=30.0) is False
    assert clock["now"] >= 230


def test_an_app_that_cannot_load_says_so_at_once_and_asks_the_next_start_for_a_repair(monkeypatch, tmp_path):
    def broken() -> None:
        raise ModuleNotFoundError("No module named 'dotenv'", name="dotenv")

    monkeypatch.setattr(main, "_run_server", broken)
    monkeypatch.setattr(sys, "prefix", str(tmp_path))
    main._serve_for_window()
    assert startup_status.get_failure() == main.APP_BROKEN
    assert (tmp_path / ".mm_failed").is_file()


def test_any_other_failed_start_says_so_too_and_keeps_words_that_are_better(monkeypatch, tmp_path):
    def broken() -> None:
        raise RuntimeError("boom")

    monkeypatch.setattr(main, "_run_server", broken)
    monkeypatch.setattr(sys, "prefix", str(tmp_path))
    monkeypatch.setattr(startup_status, "_failure", None)
    main._serve_for_window()
    assert "did not start" in startup_status.get_failure()
    startup_status.fail("Another program holds the file.")
    main._serve_for_window()
    assert startup_status.get_failure() == "Another program holds the file."
    assert not (tmp_path / ".mm_failed").exists()
