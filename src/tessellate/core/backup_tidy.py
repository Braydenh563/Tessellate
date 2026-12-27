"""Old copies of a private note's text: the one rewrite of an older notebook, and
the swap of older backups for a fresh one. Beside `core/backup.py`, at its size cap."""

from __future__ import annotations

import importlib
import logging
import os
import shutil
import sqlite3
import threading
import time
from collections.abc import Callable
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from tessellate.core import afterunlock, backup, backup_records, filecheck, jobs, txguard
from tessellate.core.backup_read import open_file

#: `PRAGMA application_id` once the live file has been rewritten; it travels with the file, so a
#: notebook restored from before is rewritten too.
REWRITTEN = 0x54455332
#: The same, with words sealed that nothing has scrubbed yet (`owe_scrub`).
SCRUB_OWED = REWRITTEN + 1
#: The first SQLite that zeroes the room a split leaves on a page. Before it the row that moved stays there, whatever
#: `secure_delete` says, and is still there when its note is sealed (measured from 3.45.1 to 3.54.1: 20 of 60 files; none
#: on 3.55.0). So on those a seal is followed by the rewrite below, and its mark stays until that is done.
SPLITS_CLEARED_FROM = (3, 55, 0)
RETRY_AFTER = 7 * 24 * 3600
#: How often the rewrite starts over when somebody writes while it works, and the seconds between.
TRIES = 4
PAUSE = 5.0


#: How much of SQLite's work goes by between two looks for a request that waits: about a millisecond of it.
LOOK_EVERY = 20_000


def _giving_way(connection: sqlite3.Connection, moved: Callable[[], bool]) -> None:
    """The copy's work stops while a request waits for its answer (the owner's lag log, 2026-12-26: the first page's
    `/insights/day` 2,999 ms and `/statistics` 3,059 beside it, one disk between them). `LONGEST_HOLD` seconds of
    standing aside in all, so a busy page only puts the end off. Not for the swap: that holds the write lock.
    And it stops at the first save (`moved`): the copy is thrown away then, so finishing it was work for nothing."""
    left = afterunlock.LONGEST_HOLD

    def look() -> int:
        nonlocal left
        while afterunlock.pulse["waiting"] > 0 and left > 0:
            began = time.monotonic()
            time.sleep(afterunlock.Turns.REST)
            left -= time.monotonic() - began
        return moved()

    connection.set_progress_handler(look, LOOK_EVERY)


#: One rewrite at a time: a start's and a seal's would share the copy's name.
_REWRITING = threading.Lock()


def leaves_copies() -> bool:
    return sqlite3.sqlite_version_info < SPLITS_CLEARED_FROM


class _WrittenMeanwhile(Exception):
    """Somebody saved something after the copy was taken."""


def _mark(connection) -> int:  # noqa: ANN001  # SQLAlchemy Connection
    return connection.exec_driver_sql("PRAGMA application_id").scalar()


def owe_scrub(connection) -> None:  # noqa: ANN001  # SQLAlchemy Connection
    """Words are being sealed in this transaction: marked in the file with them, so a kill or a full
    disk before the scrub has the next start do it. A notebook still to be rewritten needs no mark.
    The writer is taken first: a pragma opens no transaction, so the mark was saved on its own, and the job for
    an earlier seal could finish and clear it before this one's words were sealed."""
    txguard.begin_write(connection)
    if _mark(connection) == REWRITTEN:
        connection.exec_driver_sql(f"PRAGMA application_id = {SCRUB_OWED}")


def scrub_paid(connection) -> None:  # noqa: ANN001  # SQLAlchemy Connection
    """In the transaction that merged the search tables, so nothing sealed since is forgotten.
    An SQLite that leaves copies on its pages still owes the rewrite, which pays it."""
    if _mark(connection) == SCRUB_OWED and not leaves_copies():
        connection.exec_driver_sql(f"PRAGMA application_id = {REWRITTEN}")


def scrub_owed(engine) -> bool:  # noqa: ANN001  # SQLAlchemy Engine
    with engine.connect() as connection:
        return _mark(connection) == SCRUB_OWED


def copies_owed(engine) -> bool:  # noqa: ANN001  # SQLAlchemy Engine
    """Whether words were sealed whose old copies this SQLite may have left on a page (`SPLITS_CLEARED_FROM`)."""
    return leaves_copies() and scrub_owed(engine)


def clear_copies(engine) -> None:  # noqa: ANN001  # SQLAlchemy Engine
    """The rewrite after a seal, run as a job; again for a note sealed while it worked."""
    with afterunlock.turn():  # else the launch's other work saves something under the copy, which starts it over
        while copies_owed(engine) and rewrite_old_pages(engine):
            pass


def empty_log(connection) -> bool:  # noqa: ANN001  # a DB-API connection, pooled or not
    """Put what the write-ahead log holds into the file and empty it; False when somebody was reading or writing.
    Never `TRUNCATE` with a wait: it takes the write lock first and then waits for every reader, so each save in the app
    waited out the longest read with it (2.8 s of a 3 s timeout beside one open read, and the app's is 15 s;
    L-general-12900)."""
    connection.execute("PRAGMA wal_checkpoint(PASSIVE)").fetchall()  # the long part, which holds nobody up
    patience = connection.execute("PRAGMA busy_timeout").fetchone()[0]
    connection.execute("PRAGMA busy_timeout=0")
    try:
        return not connection.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0]
    finally:
        connection.execute(f"PRAGMA busy_timeout={int(patience)}")


def empty_log_soon(engine) -> None:  # noqa: ANN001  # SQLAlchemy Engine
    """`empty_log` now, or by a job as soon as nobody is in the way."""
    emptied = False
    try:
        with closing(engine.raw_connection()) as connection:
            emptied = empty_log(connection)
    except Exception:  # noqa: BLE001  # the job tries again
        logging.getLogger(__name__).warning("could not empty the write-ahead log", exc_info=True)
    if not emptied:
        jobs.enqueue("empty-log", empty_log_when_free, engine, dedupe_key="empty-log")


#: The seconds between two tries to empty the log, doubled up to the second, and how long it is tried for.
LOG_PAUSES = (0.05, 2.0)
LOG_TRIED_FOR = 60.0


def empty_log_when_free(engine) -> bool:  # noqa: ANN001  # SQLAlchemy Engine
    """`empty_log` until it is done, as a job: the log can still hold a private note's words from before its seal. One
    that is never free is emptied when the app closes, or at the next start after a crash (`database_manager`)."""
    pause, until = LOG_PAUSES[0], time.monotonic() + LOG_TRIED_FOR
    while True:
        with closing(engine.raw_connection()) as connection:
            if empty_log(connection):
                return True
        if jobs.stop_requested():
            return False
        if time.monotonic() > until:
            logging.getLogger(__name__).warning("the write-ahead log was in use for %d s: it is emptied when the app closes", LOG_TRIED_FOR)
            return False
        time.sleep(pause)
        pause = min(pause * 2, LOG_PAUSES[1])


def rewrite_due(engine) -> bool:  # noqa: ANN001  # SQLAlchemy Engine
    """Whether this notebook is from before every connection zeroed what it freed."""
    with engine.connect() as connection:
        return _mark(connection) not in (REWRITTEN, SCRUB_OWED)


def rewrite_old_pages(engine) -> bool:  # noqa: ANN001  # SQLAlchemy Engine
    """Rewrite a notebook from before every connection zeroed what it freed, once (SEC-03): its
    free pages can still hold the text of notes made private since. And one with copies owed
    (`copies_owed`), after a seal. True when it did the work.

    The slow part (a `VACUUM`, both search tables filled again, the check) is done on a copy beside
    the notebook, so nobody waits for it. Only putting the copy's pages back takes the write lock,
    in one transaction: 0.1 s for a 64 MB notebook, 0.33 s for 188 MB, where a `VACUUM` in place held
    it 0.8 s and 3.0 s on the same disk. Anything saved after the copy was taken makes the
    copy stale: it is thrown away and taken again. A kill at any point leaves the notebook as it was
    or rewritten, and the next start begins again. With less free space than twice the database it
    is left for a later start, and after a failure it waits a week, so a full disk is not met at
    every launch.
    """
    with _REWRITING:
        return _rewrite(engine)


def _rewrite(engine) -> bool:  # noqa: ANN001  # SQLAlchemy Engine
    database = Path(engine.url.database)
    old = rewrite_due(engine)
    failed = database.with_name("rewrite-failed")
    if not (old or copies_owed(engine)) or (failed.exists() and time.time() - failed.stat().st_mtime < RETRY_AFTER):
        return False
    log = logging.getLogger(__name__)
    needed = 2 * database.stat().st_size
    if shutil.disk_usage(database.parent).free < needed:
        log.warning("old copies of text are still in the database file: clearing them needs %d MB free", needed // 2**20 + 1)
        return False
    fresh = database.with_name(f"{database.name}.partial")
    try:
        for attempt in range(TRIES):
            if attempt:
                time.sleep(PAUSE)
                afterunlock.hold_for_calm()
            try:
                _swap_in_a_clean_copy(database, fresh, refill=old)
                break
            except _WrittenMeanwhile:
                log.info("the notebook was written to while old copies of text were cleared: starting over")
        else:
            log.warning("old copies of text are still in the database file: it was in use, so the next start tries again")
            return False
        empty_log_soon(engine)
    except Exception as exc:
        #: A full or failing disk is not met again for a week; "database is locked" passes by itself.
        if isinstance(exc, OSError) or any(words in str(exc) for words in ("disk is full", "disk I/O error")):
            failed.touch()
        raise
    finally:
        fresh.unlink(missing_ok=True)
    failed.unlink(missing_ok=True)
    return True


def _open(path: Path) -> sqlite3.Connection:
    #: `rw`: one that has gone (another program's clean-up) is an error, never made again empty and put in the notebook's place.
    connection = open_file(path, "rw", isolation_level=None, timeout=5)
    connection.execute("PRAGMA secure_delete=ON")
    return connection


def _held(connection: sqlite3.Connection) -> dict[str, int]:
    """Every table and how many rows it has, the search tables' own left out: a merge changes those."""
    names = connection.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' AND name NOT LIKE '%fts%' AND name NOT LIKE 'search_index%'")
    return {name: connection.execute(f'SELECT count(*) FROM "{name}"').fetchone()[0] for (name,) in names.fetchall()}  # noqa: S608  # the notebook's own names


def _swap_in_a_clean_copy(database: Path, fresh: Path, refill: bool = True) -> None:
    fresh.unlink(missing_ok=True)
    os.close(os.open(fresh, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
    with closing(_open(database)) as live, closing(_open(database)) as watch:
        #: Moves when any other connection commits; read before the copy, so no save falls between.
        version = "PRAGMA data_version"
        taken = watch.execute(version).fetchone()

        def moved() -> bool:
            return watch.execute(version).fetchone() != taken

        _giving_way(live, moved)
        try:
            live.execute("VACUUM INTO ?", (str(fresh),))
            _refresh(live, fresh, refill, moved)
        except sqlite3.OperationalError as exc:
            if "interrupted" in str(exc) and moved():
                raise _WrittenMeanwhile from exc
            raise


def _refresh(live: sqlite3.Connection, fresh: Path, refill: bool, moved: Callable[[], bool]) -> None:
    """The copy filled, checked and put back in the notebook's place."""
    with closing(_open(fresh)) as copy:
        _giving_way(copy, moved)
        copy.execute("PRAGMA journal_mode=OFF")  # a copy that fails is thrown away
        copy.execute("PRAGMA synchronous=OFF")
        copy.execute("PRAGMA temp_store=FILE")
        copy.execute("BEGIN")
        #: Both indexes emptied and refilled: what a delete left in them before `secure-delete`.
        if refill:
            importlib.import_module("tessellate.search.index_store").repopulate(copy)
        copy.execute(f"PRAGMA application_id = {REWRITTEN}")
        copy.execute("COMMIT")
        backup.optimize_fts(copy)
        damage, _index = filecheck.check(copy)
        if damage:
            raise sqlite3.DatabaseError(f"the rewritten copy did not pass its check: {damage[0]}")
        if _held(copy) != _held(live):
            if moved():
                raise _WrittenMeanwhile
            raise sqlite3.DatabaseError("the rewritten copy does not hold what the notebook does")

        def unchanged(_status: int, left: int, _pages: int) -> None:
            #: Nothing left: it is committed, and the change `watch` sees is this one.
            if left and moved():
                raise _WrittenMeanwhile

        for connection in (live, copy):
            connection.set_progress_handler(None, 0)
        #: The first step takes the write lock and the last one commits, so there are always two:
        #: `unchanged` then looks while nobody else can write, and raising rolls it all back.
        pages = copy.execute("PRAGMA page_count").fetchone()[0]
        copy.backup(live, pages=max(1, min(1024, pages // 2)), progress=unchanged)


def only_elsewhere(data_dir: Path) -> list[dict]:
    """The backups in the second folder that are not in this one (each prunes on its own), so
    replacing older copies can offer them too."""
    aside = backup.copy_dir(data_dir)
    if aside is None or not aside.is_dir():
        return []
    here = {path.name for path in backup.backup_files(data_dir)}
    return [
        {"name": path.name, "created_at": datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).isoformat()}
        for path in sorted(aside.iterdir())
        if path.name not in here and _ours(path.name) and path.is_file() and path.stat().st_size
    ]


def _ours(name: str) -> bool:
    return name.startswith(("tessellate-", "memorymap-")) and name.endswith((".db", ".db.gz"))  # brand: keep


def _kept_in(folder: Path) -> dict[str, Path]:
    """The backups a folder holds, by name: a name asked for is looked up here, never joined to a path."""
    return {path.name: path for path in folder.iterdir() if _ours(path.name) and path.is_file() and not path.is_symlink()}


def delete_named(data_dir: Path, names: list[str], fresh: str) -> tuple[int, str]:
    """Delete these backups, and their copies in the person's second folder only when the
    `fresh` one is there and reads back: otherwise those are the only copies on that drive.
    Returns how many went here, and why copies there were kept (empty when none were)."""
    folder = backup.backups_dir(data_dir)
    aside = backup.copy_dir(data_dir)
    trouble = _not_copied(folder / fresh, aside) if aside is not None else ""
    #: Each folder's own list: the new backup's prune may have taken one from either already.
    here = _kept_in(folder)
    there: dict[str, Path] = {}
    if aside is not None and not trouble:
        try:
            there = _kept_in(aside)
        except OSError as exc:
            trouble = _undeleted(aside, exc)
    deleted = 0
    for name in dict.fromkeys(names):
        if name == fresh or not (name in here or name in there):
            continue
        gone = name in here
        if gone:
            backup.delete_backup(here[name])
        if name in there and not trouble:
            try:
                backup.delete_backup(there[name])
                gone = True
            except OSError as exc:
                trouble = _undeleted(aside, exc)
        deleted += gone
    return deleted, trouble


def _undeleted(aside: Path | None, exc: OSError) -> str:
    return f"Copies in {aside} could not be deleted: {exc.strerror or 'the disk refused it'}."


def _not_copied(made: Path, aside: Path) -> str:
    """Why the fresh backup is not safely in `aside`, or nothing when it is."""
    why = ""
    try:
        if (aside / made.name).is_file():
            backup.verify_copy(aside / made.name)
        else:
            why = str(backup_records.read_record(made).get("copy_error") or f"{aside} does not have it")
    except OSError as exc:
        why = exc.strerror or "it could not be read"
    return f"The copies in {aside} are still kept, because the fresh backup did not reach it: {why}" if why else ""
