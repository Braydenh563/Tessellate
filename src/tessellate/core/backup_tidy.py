"""Old copies of a private note's text: the one rewrite of an older notebook, and
the swap of older backups for a fresh one. Beside `core/backup.py`, at its size cap."""

from __future__ import annotations

import importlib
import logging
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path

from tessellate.core import backup, backup_records

#: `PRAGMA application_id` once the live file has been rewritten; it travels with the file, so a
#: notebook restored from before is rewritten too.
REWRITTEN = 0x54455332
RETRY_AFTER = 7 * 24 * 3600


def rewrite_old_pages(engine) -> bool:  # noqa: ANN001  # SQLAlchemy Engine
    """Rewrite a notebook from before every connection zeroed what it freed, once (SEC-03): its
    free pages can still hold the text of notes made private since. True when it did the work.

    `VACUUM` holds the write lock while it runs (0.5 s or less at 5,000 notes), so it is a startup
    maintenance step, not a request. Its working copy goes to disk (`temp_store=FILE`; in memory a
    401 MB notebook took 400 MB of RAM). With less free space than twice the database it is left for
    a later start, and after a failure it waits a week, so a full disk is not met at every launch.
    """
    database = Path(engine.url.database)
    failed = database.with_name("rewrite-failed")
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        if connection.exec_driver_sql("PRAGMA application_id").scalar() == REWRITTEN:
            return False
        if failed.exists() and time.time() - failed.stat().st_mtime < RETRY_AFTER:
            return False
        needed = 2 * database.stat().st_size
        if shutil.disk_usage(database.parent).free < needed:
            logging.getLogger(__name__).warning(
                "old copies of text are still in the database file: clearing them needs %d MB free", needed // 2**20 + 1
            )
            return False
        connection.exec_driver_sql("PRAGMA temp_store=FILE")
        try:
            #: Both indexes emptied and refilled: what a delete left in them before `secure-delete`.
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            try:
                importlib.import_module("tessellate.search.index_store").repopulate(connection)
                connection.exec_driver_sql("COMMIT")
            except Exception:
                connection.exec_driver_sql("ROLLBACK")
                raise
            backup.optimize_fts(connection)
            connection.exec_driver_sql("VACUUM")
        except Exception as exc:
            #: A full or failing disk is not met again for a week; "database is locked" passes by itself.
            if isinstance(exc, OSError) or any(words in str(exc) for words in ("disk is full", "disk I/O error")):
                failed.touch()
            raise
        finally:
            connection.exec_driver_sql("PRAGMA temp_store=MEMORY")  # the pooled connection's own setting
        connection.exec_driver_sql(f"PRAGMA application_id = {REWRITTEN}")
        connection.exec_driver_sql("PRAGMA wal_checkpoint(TRUNCATE)")
    failed.unlink(missing_ok=True)
    return True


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


def delete_named(data_dir: Path, names: list[str], fresh: str) -> tuple[int, str]:
    """Delete these backups, and their copies in the person's second folder only when the
    `fresh` one is there and reads back: otherwise those are the only copies on that drive.
    Returns how many went here, and why copies there were kept (empty when none were)."""
    folder = backup.backups_dir(data_dir)
    aside = backup.copy_dir(data_dir)
    trouble = _not_copied(folder / fresh, aside) if aside is not None else ""
    deleted = 0
    for name in names:
        #: By name in each folder: the new backup's own prune may have taken it from one already.
        if name == fresh or backup.backup_path(name, data_dir) is None or Path(name).name != name:
            continue
        if not _ours(name):
            continue
        here = folder / name
        gone = here.is_file()
        if gone:
            here.unlink()
            backup.forget_record(here)
        if aside is not None and not trouble:
            try:
                gone = gone or (aside / name).is_file()
                (aside / name).unlink(missing_ok=True)
                backup_records.record_path(aside / name).unlink(missing_ok=True)
            except OSError as exc:
                trouble = f"Copies in {aside} could not be deleted: {exc.strerror or exc}."
        deleted += gone
    return deleted, trouble


def _not_copied(made: Path, aside: Path) -> str:
    """Why the fresh backup is not safely in `aside`, or nothing when it is."""
    try:
        if not (aside / made.name).is_file():
            raise OSError(backup_records.read_record(made).get("copy_error") or f"{aside} does not have it")
        backup.verify_copy(aside / made.name)
    except OSError as exc:
        return f"The copies in {aside} are still kept, because the fresh backup did not reach it: {exc}"
    return ""
