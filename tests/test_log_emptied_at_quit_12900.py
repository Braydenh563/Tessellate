"""The write-ahead log can hold a private note's words from before its seal. A read that is open then keeps them there; they
leave when it ends, and at the latest when the app is quit, which on the desktop is `os._exit` and runs no lifespan
(L-general-12900, review of 2026-12-27)."""

from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
import textwrap
import time
from pathlib import Path

import pytest

from tessellate.core import deps, jobs, log_emptier

PACKAGES = str(Path(deps.__file__).resolve().parents[2])
WORDS = b"quokkatown"

#: A note is made private while a read is open; then Quit is pressed, before anything has tried the log again.
QUIT = """
    import sqlite3, sys, threading
    from types import SimpleNamespace
    from tessellate import __main__ as launcher
    from fastapi.testclient import TestClient
    from tessellate.api.app import create_app
    from tessellate.core import deps, log_emptier

    log_emptier.PAUSES = (600.0, 600.0)  # nothing tries again before the quit
    client = TestClient(create_app(), client=("127.0.0.1", 50000))
    deps.init_app_state()
    database = deps.get_config().db_path
    token = client.post("/auth/setup", json={"password": "testpassword123"}).json()["token"]
    client.headers["X-Auth-Token"] = token
    note = client.post("/entries", json={"content": "The safe is behind the quokkatown painting."}).json()
    reader = sqlite3.connect(database, isolation_level=None, check_same_thread=False)
    reader.execute("BEGIN")
    reader.execute("SELECT count(*) FROM entries").fetchone()
    sealed = client.post(f"/entries/{note['id']}/privacy", json={"private": True})
    assert sealed.status_code == 200, sealed.text
    wal = open(f"{database}-wal", "rb").read()
    print("held" if b"quokkatown" in wal else "not held", flush=True)
    if sys.argv[1] == "ended":
        reader.close()
    elif sys.argv[1] == "ending":
        threading.Timer(0.5, reader.close).start()
    window = SimpleNamespace(hide=lambda: None, destroy=lambda: None)
    launcher._quit_from_app(window)
    print("still here")
"""


def _quit(data: Path, reader: str) -> bytes:
    env = {**os.environ, "PYTHONPATH": PACKAGES, "TESSELLATE_DATA_DIR": str(data), "TESSELLATE_NO_AUTO_INSTALL": "1"}
    env.pop("PYTEST_CURRENT_TEST", None)
    done = subprocess.run([sys.executable, "-c", textwrap.dedent(QUIT), reader], env=env, capture_output=True, text=True, timeout=120, check=False)
    assert done.returncode == 0, done.stderr[-2000:]
    assert "held" in done.stdout.split("\n") and "still here" not in done.stdout, done.stdout
    log = data / "tessellate.db-wal"
    return log.read_bytes() if log.exists() else b""


@pytest.mark.parametrize("reader", ["ended", "ending"])
def test_a_desktop_quit_leaves_no_private_words_in_the_log(tmp_path, reader):
    assert WORDS not in _quit(tmp_path, reader)


def test_a_read_that_outlasts_the_quit_does_not_hold_it_and_the_next_start_empties_the_log(tmp_path):
    assert WORDS in _quit(tmp_path, "open"), "or this test proves nothing"
    env = {**os.environ, "PYTHONPATH": PACKAGES, "TESSELLATE_DATA_DIR": str(tmp_path)}
    env.pop("PYTEST_CURRENT_TEST", None)
    start = "import os\nfrom tessellate.core import deps\nfrom tessellate.ai import wiring\nwiring.register()\ndeps.init_app_state()\nos._exit(0)"
    subprocess.run([sys.executable, "-c", start], env=env, timeout=120, check=True)
    log = tmp_path / "tessellate.db-wal"
    assert not log.exists() or WORDS not in log.read_bytes()


def test_a_start_that_finds_the_log_held_keeps_trying(held):
    """Another copy, or a backup tool, reading at that moment: nothing in that run tried again."""
    from tessellate.core.database_manager import DatabaseManager

    log, reader = held
    again = DatabaseManager(Path(str(log).removesuffix("-wal")))
    try:
        assert WORDS in log.read_bytes() and log_emptier.owed()
        reader.close()
        assert _until(lambda: WORDS not in log.read_bytes())
    finally:
        again.engine.dispose()


def test_the_update_empties_the_log_before_the_installer_takes_over(app_state, monkeypatch):
    from tessellate.api import routes_update

    said = []
    monkeypatch.setattr(routes_update, "EXIT_DELAY_SECONDS", 0)
    monkeypatch.setattr(routes_update.os, "_exit", lambda code: said.append("exit"))
    monkeypatch.setattr(log_emptier, "at_quit", lambda *_a, **_k: said.append("emptied"))
    state = routes_update._ApplyState()
    state.outcome = "launched"
    monkeypatch.setattr(routes_update, "_state", state)
    routes_update._exit_once_launched()
    assert said == ["emptied", "exit"]


# --- while the app runs -------------------------------------------------------


@pytest.fixture
def held(app_state, monkeypatch):
    """The words in the log, and the open read that keeps them there."""
    monkeypatch.setattr(log_emptier, "PAUSES", (0.01, 0.02))
    database = deps.get_config().db_path
    with deps.get_db().engine.begin() as connection:
        connection.exec_driver_sql("CREATE TABLE beside (words TEXT)")
        connection.exec_driver_sql("INSERT INTO beside VALUES ('quokkatown')")
    reader = sqlite3.connect(database, isolation_level=None, check_same_thread=False)
    reader.execute("BEGIN")
    reader.execute("SELECT count(*) FROM beside").fetchone()
    yield Path(f"{database}-wal"), reader
    reader.close()
    log_emptier.stop()


def _until(done) -> bool:
    end = time.monotonic() + 20
    while not done() and time.monotonic() < end:
        time.sleep(0.02)
    return bool(done())


def test_it_waits_behind_no_other_work(held):
    """The lane it shared is one wide: a re-index of a large notebook held the words for its minutes."""
    import threading

    log, reader = held
    busy = threading.Event()
    jobs.enqueue("reindex", busy.wait, 60)
    try:
        log_emptier.soon(deps.get_db().engine)
        assert WORDS in log.read_bytes()
        reader.close()
        assert _until(lambda: WORDS not in log.read_bytes())
    finally:
        busy.set()


def test_it_does_not_give_up(held, monkeypatch, caplog):
    log, reader = held
    monkeypatch.setattr(log_emptier, "OFTEN_FOR", 0.05)
    monkeypatch.setattr(log_emptier, "SELDOM", 0.05)
    log_emptier.soon(deps.get_db().engine)
    assert _until(lambda: "still in use" in caplog.text), "the slow tries have begun"
    assert WORDS in log.read_bytes()
    reader.close()
    assert _until(lambda: WORDS not in log.read_bytes())
    assert _until(lambda: not log_emptier.owed())
    assert caplog.text.count("still in use") == 1


def test_a_seal_during_a_try_is_owed_a_try_of_its_own(held, monkeypatch):
    """One that asks while an earlier one's try succeeds has words the try may not have seen."""
    _log, reader = held
    reader.close()
    engine, tries, real = deps.get_db().engine, [], log_emptier.empty_log

    def second_seal_meanwhile(connection):
        tries.append(1)
        emptied = real(connection)
        if len(tries) == 1:
            with log_emptier._lock:
                log_emptier._owed[log_emptier._file(engine)] += 1
        return emptied

    monkeypatch.setattr(log_emptier, "empty_log", second_seal_meanwhile)
    log_emptier.soon(engine)
    assert _until(lambda: not log_emptier.owed())
    assert len(tries) == 2


def test_a_quit_ends_its_wait(held, monkeypatch):
    """The pause here is ten minutes: only being told to stop ends it."""
    monkeypatch.setattr(log_emptier, "PAUSES", (600.0, 600.0))
    log_emptier.soon(deps.get_db().engine)
    assert log_emptier.owed()
    jobs.stop_threads()  # what the app's shutdown calls
    assert _until(lambda: not any(row["name"] == "empty-log" for row in jobs.threads()))


def test_a_restore_has_the_file_to_itself(held):
    """Windows refuses to replace a file somebody has open; the emptying is no pool job, so a restore asks it by name."""
    log, reader = held
    reader.close()
    with log_emptier.held():
        log_emptier.soon(deps.get_db().engine)
        assert WORDS in log.read_bytes() and log_emptier.owed()
    assert _until(lambda: WORDS not in log.read_bytes())


def test_the_restore_route_asks(client, monkeypatch):
    from contextlib import contextmanager

    asked = []

    @contextmanager
    def held():
        asked.append("held")
        yield

    monkeypatch.setattr(log_emptier, "held", held)
    name = client.post("/backups").json()["name"]
    restored = client.post("/backups/restore", json={"name": name})
    assert restored.status_code == 200
    assert asked == ["held"]


def test_a_notebook_that_is_gone_is_forgotten(tmp_path):
    from types import SimpleNamespace

    gone = SimpleNamespace(url=SimpleNamespace(database=str(tmp_path / "gone.db")))
    log_emptier.soon(gone)
    assert not log_emptier.owed() and not (tmp_path / "gone.db").exists()
    log_emptier.soon(SimpleNamespace(url=SimpleNamespace(database=None)))
    assert not log_emptier.owed()
