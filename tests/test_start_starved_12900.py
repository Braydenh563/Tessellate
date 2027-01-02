"""Files, pages and saves do not wait on the launch's own work (L-general-12900, the owner's Windows log of 2026-12-27).

In the first half minute a style sheet took 4.8 s, `/resurface` 10.9 s and `/health` more than its second, while the
housekeeping, the insight reads and the clearing of private text ran. Three causes, each measured: the window's own long
poll counted as a request being answered, so every piece of that work stood aside for its longest hold; emptying the
write-ahead log held the write lock until the last reader left; and every thread at work took its 5 ms of the interpreter
each time a file's answer needed it back.
"""

from __future__ import annotations

import asyncio
import gc
import sqlite3
import statistics
import sys
import threading
import time
import urllib.request
from pathlib import Path
from types import SimpleNamespace

import pytest

from tessellate.api import routes_auth, routes_auth_lan
from tessellate.api.app import RevalidatedStatic
from tessellate.api.app_guards import RequestPulse
from tessellate.core import afterunlock, backup_tidy, concurrency, deps, gcpace, lantrust, log_emptier
from tests._live_server import server
from tests._wait import Patience


@pytest.fixture
def quiet(monkeypatch):
    monkeypatch.setitem(afterunlock.pulse, "waiting", 0)
    monkeypatch.setitem(afterunlock.pulse, "at", 0.0)


# --- the long poll -----------------------------------------------------------


def test_the_windows_own_long_poll_is_not_a_request_being_answered(quiet, app_state, monkeypatch):
    seen: list[tuple[str, int]] = []

    async def change(_since, _seconds):
        seen.append(("held", afterunlock.pulse["waiting"]))
        return True

    monkeypatch.setattr(lantrust, "wait_version_change", change)
    monkeypatch.setattr(routes_auth, "_require_this_computer", lambda _request: None)

    class Window:
        async def is_disconnected(self):
            return False

    async def app(_scope, _receive, send):
        seen.append(("before", afterunlock.pulse["waiting"]))
        await routes_auth_lan.lan_watch(Window(), 0, deps.get_config())
        seen.append(("answering", afterunlock.pulse["waiting"]))
        await send({"type": "http.response.start", "status": 200, "headers": []})

    async def nowhere(_message=None):
        return {}

    scope = {"type": "http", "method": "GET", "path": "/auth/lan-watch", "headers": [], "client": ("127.0.0.1", 1)}
    asyncio.run(RequestPulse(app)(scope, nowhere, nowhere))
    assert seen == [("before", 1), ("held", 0), ("answering", 1)]
    assert afterunlock.pulse["waiting"] == 0


def test_a_poll_that_is_closed_while_it_waits_is_counted_back(quiet):
    afterunlock.pulse["waiting"] = 1
    with pytest.raises(asyncio.CancelledError), afterunlock.only_waiting():
        raise asyncio.CancelledError
    assert afterunlock.pulse["waiting"] == 1


def test_one_long_answer_does_not_stretch_a_second_of_work_over_minutes(quiet, monkeypatch):
    """115 s for 46 notes: a second's wait after every 5 ms, for as long as something was being answered."""
    now = [100.0]
    monkeypatch.setattr(afterunlock.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(afterunlock.time, "sleep", lambda seconds: now.__setitem__(0, now[0] + seconds))
    afterunlock.pulse["waiting"] = 1
    turns, worked = afterunlock.Turns(), 0.0
    for _ in range(200):
        now[0] += 0.006
        worked += 0.006
        turns.rest()
    assert now[0] - 100.0 - worked < afterunlock.LONGEST_HOLD + 200 * 0.003


# --- the write-ahead log ------------------------------------------------------


def _database() -> Path:
    return deps.get_config().data_dir / "tessellate.db"


def _log_bytes() -> bytes:
    log = _database().with_name("tessellate.db-wal")
    return log.read_bytes() if log.exists() else b""


@pytest.fixture
def reader(app_state):
    """A read that stays open, as a long page of the notes does."""
    connection = sqlite3.connect(_database(), isolation_level=None, check_same_thread=False)
    connection.execute("BEGIN")
    connection.execute("SELECT count(*) FROM entries").fetchone()
    yield connection
    connection.close()


def _write(words: str) -> None:
    with sqlite3.connect(_database(), timeout=0) as db:  # no patience: a held lock fails it
        db.execute("CREATE TABLE IF NOT EXISTS beside (words TEXT)")
        db.execute("INSERT INTO beside VALUES (?)", (words,))
    db.close()


def test_emptying_the_log_does_not_wait_for_a_reader(reader):
    """The wait held the write lock, so every save waited it out too. Ten minutes of patience here: a wait would show."""
    _write("quokkatown")
    answers = []

    def empty():
        with deps.get_db().engine.connect() as connection:
            connection.exec_driver_sql("PRAGMA busy_timeout=600000")
            answers.append(log_emptier.empty_log(connection.connection))
            answers.append(connection.exec_driver_sql("PRAGMA busy_timeout").scalar())
            connection.exec_driver_sql(f"PRAGMA busy_timeout={concurrency.WRITE_WAIT_MS}")

    trying = threading.Thread(target=empty, daemon=True)
    trying.start()
    trying.join(60)
    assert answers == [False, 600000], "the reader still needs the log, and nobody waits for it"
    _write("nothing holds the lock")


def test_the_wait_for_a_lock_is_as_it_was_after(app_state):
    with deps.get_db().engine.connect() as connection:
        asked = connection.exec_driver_sql("PRAGMA busy_timeout").scalar()
        assert log_emptier.empty_log(connection.connection) is True
        assert connection.exec_driver_sql("PRAGMA busy_timeout").scalar() == asked > 0


@pytest.mark.usefixtures("open_vault")
def test_private_words_leave_the_log_as_soon_as_the_reader_does(client, monkeypatch):
    """It was tried once, held the lock for 15 s, and was then left for the next seal or the app's end."""
    monkeypatch.setattr(log_emptier, "PAUSES", (0.01, 0.02))
    monkeypatch.setattr(backup_tidy, "SPLITS_CLEARED_FROM", (3, 0, 0))  # no rewrite: the log alone is looked at
    note = client.post("/entries", json={"content": "The safe is behind the quokkatown painting."}).json()
    connection = sqlite3.connect(_database(), isolation_level=None)
    connection.execute("BEGIN")
    connection.execute("SELECT count(*) FROM entries").fetchone()
    try:
        sealed = client.post(f"/entries/{note['id']}/privacy", json={"private": True})
        assert sealed.status_code == 200
        _write("saved")  # nothing holds the lock
        assert b"quokkatown" in _log_bytes(), "the reader holds it there, or this test proves nothing"
    finally:
        connection.close()
    patience = Patience(20)
    while (b"quokkatown" in _log_bytes() or log_emptier.owed()) and patience.left():
        time.sleep(0.02)
    assert b"quokkatown" not in _log_bytes()


def test_the_rewrite_stops_at_a_save_instead_of_finishing_a_copy_it_throws_away(app_state, monkeypatch):
    engine = deps.get_db().engine
    monkeypatch.setattr(backup_tidy, "LOOK_EVERY", 50)
    monkeypatch.setattr(backup_tidy, "PAUSE", 0)
    optimize, refilled = backup_tidy.backup.optimize_fts, []
    from tessellate.search import index_store

    fill = index_store.repopulate

    def saved_under(copy):
        if not refilled:
            _write("meanwhile")
        refilled.append(1)
        fill(copy)

    merged = []
    monkeypatch.setattr(index_store, "repopulate", saved_under)
    monkeypatch.setattr(backup_tidy.backup, "optimize_fts", lambda copy: (merged.append(1), optimize(copy)))
    assert backup_tidy.rewrite_old_pages(engine) is True
    assert len(refilled) == 2 and len(merged) == 1, "the first copy was finished though a save had made it stale"


def test_the_clearing_waits_its_turn_among_the_launch_work(app_state, monkeypatch):
    monkeypatch.setattr(backup_tidy, "copies_owed", lambda _engine: order.append("cleared") or False)
    order: list[str] = []
    with afterunlock.turn():
        clearing = threading.Thread(target=backup_tidy.clear_copies, args=(deps.get_db().engine,))
        clearing.start()
        clearing.join(0.2)
        order.append("the piece before")
    clearing.join(10)
    assert order == ["the piece before", "cleared"]


# --- the interpreter ----------------------------------------------------------


def test_a_start_shares_the_interpreter_in_short_turns():
    kept, thresholds = sys.getswitchinterval(), gc.get_threshold()
    try:
        gcpace.begin()
        assert sys.getswitchinterval() == pytest.approx(0.001)
    finally:
        sys.setswitchinterval(kept)
        gc.set_threshold(*thresholds)


def test_windows_clock_is_fine_for_the_start_and_given_back(monkeypatch):
    import ctypes

    said, given_back = [], []

    class Winmm:
        def timeBeginPeriod(self, ms):  # noqa: N802  # Windows' own name
            said.append(("begin", ms))
            return 0

        def timeEndPeriod(self, ms):  # noqa: N802
            said.append(("end", ms))

    monkeypatch.setattr(ctypes, "WinDLL", lambda _name: Winmm(), raising=False)
    monkeypatch.setattr(gcpace, "sys", SimpleNamespace(platform="linux"))
    gcpace.fine_clock(lambda *_: pytest.fail("not on this system"))
    monkeypatch.setattr(gcpace, "sys", SimpleNamespace(platform="win32"))
    monkeypatch.setattr(gcpace, "gc", SimpleNamespace(get_threshold=lambda: gcpace.THRESHOLDS))
    gcpace.fine_clock(lambda seconds, fn: given_back.append((seconds, fn)))
    assert said == [("begin", 1)]
    [(seconds, end)] = given_back
    end()
    assert said[-1] == ("end", 1) and seconds == gcpace.TICK_HELD_SECONDS


def test_a_file_in_memory_is_answered_without_a_worker_thread(tmp_path, monkeypatch):
    (tmp_path / "js").mkdir()
    (tmp_path / "js" / "words.js").write_text("const words = 1;\n" * 80)
    files = RevalidatedStatic(directory=tmp_path)
    scope = {"type": "http", "method": "GET", "path": "/js/words.js", "headers": [(b"accept-encoding", b"gzip")]}
    first = asyncio.run(files.get_response("js/words.js", scope))

    async def no_thread(*_args, **_kwargs):
        raise AssertionError("a thread's hand-over waits behind every thread at work")

    monkeypatch.setattr("anyio.to_thread.run_sync", no_thread)
    again = asyncio.run(files.get_response("js/words.js", scope))
    assert (again.status_code, again.body) == (first.status_code, first.body) and again.headers["etag"] == first.headers["etag"]
    asked = {**scope, "headers": [*scope["headers"], (b"if-none-match", first.headers["etag"].encode())]}
    assert asyncio.run(files.get_response("js/words.js", asked)).status_code == 304


def test_a_file_not_in_memory_is_looked_up_once(tmp_path, monkeypatch):
    """The first look is on the event loop: a slow disk or a virus check there holds up every other answer."""
    (tmp_path / "dot.png").write_bytes(b"\x89PNG" * 40)
    files = RevalidatedStatic(directory=tmp_path)
    looks, real = [], files.lookup_path
    monkeypatch.setattr(files, "lookup_path", lambda path: looks.append(path) or real(path))
    scope = {"type": "http", "method": "GET", "path": "/dot.png", "headers": [(b"accept-encoding", b"gzip")]}
    for _ in range(2):
        assert asyncio.run(files.get_response("dot.png", scope)).status_code == 200
    assert looks == ["dot.png", "dot.png"]


#: The app as `python -m tessellate` serves it, with four pieces of launch work that never pause at it.
BUSY_START = """
import sys, threading, time
from tessellate import __main__ as launcher
from tessellate.api import app

def grind():
    began = time.monotonic()
    while time.monotonic() - began < 60:
        sum(i * i for i in range(2000))

create = app.create_app
def create_busy():
    made = create()
    if sys.argv[1] == "long turns":
        sys.setswitchinterval(0.005)
    for _ in range(4):
        threading.Thread(target=grind, daemon=True).start()
    return made
app.create_app = create_busy
launcher._run_server()
"""


def _middle_wait(data: Path, turns: str) -> float:
    """The middle of 25 waits for one plain file, from a server that is busy with four pieces of work."""
    data.mkdir()
    took = []
    with server(data, "-c", BUSY_START, turns) as env:
        asked = urllib.request.Request(env["BASE"] + "/js/autocorrect.js", headers={"Accept-Encoding": "gzip"})
        for _ in range(26):  # the first compresses it
            began = time.monotonic()
            with urllib.request.urlopen(asked, timeout=30) as answer:
                answer.read()
            took.append(time.monotonic() - began)
    return statistics.median(took[1:])


def test_a_file_does_not_wait_for_four_pieces_of_work(tmp_path):
    """Beside them a file that takes 1 ms alone took 300 to 375 ms in the middle, and takes about 25. Measured against
    Python's own turns on the same machine, so its speed does not matter."""
    ours, pythons = _middle_wait(tmp_path / "ours", "ours"), _middle_wait(tmp_path / "pythons", "long turns")
    assert ours * 2 < pythons, f"a plain file waited {ours * 1000:.0f} ms, with Python's own turns {pythons * 1000:.0f}"
