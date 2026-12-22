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
        if not name.startswith(("tessellate-", "memorymap-")) or not name.endswith((".db", ".db.gz")):  # brand: keep
            continue
        here = folder / name
        if here.is_file():
            here.unlink()
            backup.forget_record(here)
            deleted += 1
        if aside is not None and not trouble:
            try:
                (aside / name).unlink(missing_ok=True)
                backup._record_path(aside / name).unlink(missing_ok=True)
            except OSError as exc:
                trouble = f"Copies in {aside} could not be deleted: {exc.strerror or exc}."
    return deleted, trouble


def _not_copied(made: Path, aside: Path) -> str:
    """Why the fresh backup is not safely in `aside`, or nothing when it is."""
    try:
        if not (aside / made.name).is_file():
            raise OSError(backup._read_record(made).get("copy_error") or f"{aside} does not have it")
        backup.verify_copy(aside / made.name)
    except OSError as exc:
        return f"The copies in {aside} are still kept, because the fresh backup did not reach it: {exc}"
    return ""
