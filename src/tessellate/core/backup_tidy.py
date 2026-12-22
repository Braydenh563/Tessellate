"""Old copies of a private note's text: the one rewrite of an older notebook, and
the swap of older backups for a fresh one. Beside `core/backup.py`, at its size cap."""

from __future__ import annotations

from pathlib import Path

from tessellate.core import backup

#: `PRAGMA application_id` once the live file has been rewritten; it travels with the file, so a
#: notebook restored from before is rewritten too.
REWRITTEN = 0x54455331


def rewrite_old_pages(engine) -> bool:  # noqa: ANN001  # SQLAlchemy Engine
    """Rewrite a notebook from before every connection zeroed what it freed, once (SEC-03): its
    free pages can still hold the text of notes made private since. True when it did the work.

    `VACUUM` holds the write lock while it runs (0.5 s or less at 5,000 notes), so it is a startup
    maintenance step, not a request. Busy or out of disk raises, and the next start tries again.
    """
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        if connection.exec_driver_sql("PRAGMA application_id").scalar() == REWRITTEN:
            return False
        backup.optimize_fts(connection)
        connection.exec_driver_sql("VACUUM")
        connection.exec_driver_sql(f"PRAGMA application_id = {REWRITTEN}")
        connection.exec_driver_sql("PRAGMA wal_checkpoint(TRUNCATE)")
    return True


def delete_named(data_dir: Path, names: list[str]) -> tuple[int, str]:
    """Delete these backups and their copies in the person's second folder.
    Returns how many went, and why some copies could not (empty when all did)."""
    aside = backup.copy_dir(data_dir)
    deleted, trouble = 0, ""
    for name in names:
        path = backup.backup_path(name, data_dir)
        if path is None or path not in _snapshots_resolved(backup.backups_dir(data_dir)):
            continue
        path.unlink(missing_ok=True)
        backup.forget_record(path)
        deleted += 1
        if aside is None:
            continue
        try:
            (aside / path.name).unlink(missing_ok=True)
            backup._record_path(aside / path.name).unlink(missing_ok=True)
        except OSError as exc:
            trouble = f"Copies in {aside} could not be deleted: {exc.strerror or exc}."
    if aside is not None and deleted and not aside.is_dir():
        trouble = f"{aside} is not there, so the copies in it are still kept."
    return deleted, trouble


def _snapshots_resolved(folder: Path) -> set[Path]:
    return {path.resolve() for path in backup._snapshots(folder)}
