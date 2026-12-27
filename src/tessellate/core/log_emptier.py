"""The write-ahead log emptied after a note is made private: it can still hold the words from before the seal.

Tried at once, and again on a thread of its own while a read is in the way: often for a minute, then every half minute for
as long as the app runs (L-general-12900). The desktop app ends with `os._exit`, which runs no lifespan, so its way out
asks too (`at_quit`). Only a read that outlasts that short wait, or a crash, leaves the words for the next start, which
empties the log before anything else (`DatabaseManager._scrub_after_crash`).
"""

from __future__ import annotations

import logging
import sqlite3
import threading
import time
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

from tessellate.core import jobs
from tessellate.core.backup_read import open_file

logger = logging.getLogger(__name__)

#: The seconds between two tries, doubled from the first up to the second, for this long; then the slow pace.
PAUSES = (0.05, 2.0)
OFTEN_FOR = 60.0
SELDOM = 30.0
#: How long a quit waits for a read to end. Inside `launcher_relaunch.EXIT_DEADLINE`, with the background work's own stop.
QUIT_WAIT = 2.0

_lock = threading.Lock()
#: How often each notebook's log was asked for. A try answers only what was asked before it began.
_owed: dict[str, int] = {}
_working = False
_wake = threading.Event()
#: Taken by a try while it has the file open, and by whatever needs it closed.
_file_free = threading.Lock()


def empty_log(connection) -> bool:  # noqa: ANN001  # a DB-API connection, pooled or not
    """Put what the write-ahead log holds into the file and empty it; False when somebody was reading or writing.
    Never `TRUNCATE` with a wait: it takes the write lock first and then waits for every reader, so each save in the app
    waited out the longest read with it (2.8 s of a 3 s timeout beside one open read, and the app's is 15 s)."""
    connection.execute("PRAGMA wal_checkpoint(PASSIVE)").fetchall()  # the long part, which holds nobody up
    patience = connection.execute("PRAGMA busy_timeout").fetchone()[0]
    connection.execute("PRAGMA busy_timeout=0")
    try:
        return not connection.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0]
    finally:
        connection.execute(f"PRAGMA busy_timeout={int(patience)}")


def _file(engine) -> str | None:  # noqa: ANN001  # SQLAlchemy Engine
    name = engine.url.database
    return str(Path(name).resolve()) if name and name != ":memory:" else None


def _try(path: str) -> bool:
    """One try, on a connection of its own: the pool's may all be out. A notebook that has gone has no log."""
    if not Path(path).exists():
        return True
    if not _file_free.acquire(blocking=False):
        return False
    try:
        with closing(open_file(Path(path), "rw", isolation_level=None, timeout=0)) as connection:
            connection.execute("PRAGMA journal_mode").fetchone()  # opens the file, so the log is known to it
            return empty_log(connection)
    except (sqlite3.Error, OSError):
        logger.debug("the write-ahead log could not be emptied yet", exc_info=True)
        return False
    finally:
        _file_free.release()


@contextmanager
def held() -> Iterator[None]:
    """Nothing here opens the notebook's file meanwhile: a restore is replacing it, which Windows refuses while it is open."""
    with _file_free:
        yield


def _serve(path: str) -> None:
    with _lock:
        asked = _owed.get(path)
    if asked is None or not _try(path):
        return
    with _lock:
        if _owed.get(path) == asked:
            del _owed[path]


def soon(engine) -> None:  # noqa: ANN001  # SQLAlchemy Engine
    """The log emptied now, or as soon as nobody is in the way."""
    global _working
    path = _file(engine)
    if path is None:
        return
    with _lock:
        _owed[path] = _owed.get(path, 0) + 1
    _serve(path)
    with _lock:
        start = bool(_owed) and not _working
        _working = _working or start
    if start:
        jobs.thread("empty-log", _work, stop=stop)
    else:
        _wake.set()


def _work() -> None:
    global _working
    pause, often_until, said = PAUSES[0], time.monotonic() + OFTEN_FOR, False
    while True:
        for path in owed():
            _serve(path)
        with _lock:
            if not _owed:
                _working = False
                return
        if _wake.wait(pause):  # another seal: often again
            _wake.clear()
            pause, often_until = PAUSES[0], time.monotonic() + OFTEN_FOR
        elif time.monotonic() < often_until:
            pause = min(pause * 2, PAUSES[1])
        else:
            pause = SELDOM
            if not said:
                logger.warning("the write-ahead log is still in use: it is tried again every %.0f s, when the app closes, and at the next start", SELDOM)
                said = True


def owed() -> list[str]:
    """The notebooks whose log is still to be emptied."""
    with _lock:
        return list(_owed)


def stop() -> None:
    """The thread ends at once, wherever it is; the quit's own try follows (`at_quit`)."""
    with _lock:
        _owed.clear()
    _wake.set()


def at_quit(engine, wait: float | None = None) -> bool:  # noqa: ANN001  # SQLAlchemy Engine
    """The last thing before the process ends, asked for or not: a log left beside the notebook is notes lost to whoever
    tidies the folder (INBOX 1573). False when a read was open for all of `wait` seconds (`QUIT_WAIT`)."""
    stop()
    path = _file(engine)
    until = time.monotonic() + (QUIT_WAIT if wait is None else wait)
    while path is not None and not _try(path):
        if time.monotonic() >= until:
            logger.warning("the write-ahead log was in use at the end: the next start empties it")
            return False
        time.sleep(0.05)
    return True
