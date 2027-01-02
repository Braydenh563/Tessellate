"""Local database backups.

Copies are made with SQLite's own backup API, so a backup taken while
the app is writing is still consistent. Backups live in
data/backups/, next to the database, never in the cloud, and old
ones are pruned so the folder can't grow forever.
"""

from __future__ import annotations

import contextlib
import logging
import math
import json
import os
import sqlite3
import threading
import time
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from tessellate.core import backup_age, backup_turn, clock, database_ids, filecheck, newer_notebook
from tessellate.core import backup_files as kept_files
from tessellate.core import paths, spare_room
from tessellate.core.aside import set_aside_database
from tessellate.core.filecheck import optimize_fts
from tessellate.core.backup_records import (
    ORIGINS,
    age_hours,
    forget_record,
    keep_when_making,
    make_private,
    own,
    past_keep,
    private_copy,
    read_record,
    record_path,
    write_record,
)
from tessellate.core.backup_read import _DAMAGED_READ, compress_file, open_file, readable
from tessellate.core.logbuffer import safe_value

KEEP_BACKUPS = 10
# "Scheduled": a fresh backup is taken at startup when the newest one is
# older than this: boring, reliable, and works for an app that isn't
# running 24/7.
BACKUP_EVERY_HOURS = 24


#: A skill run's silent snapshot (L-chat-832) is kept this long, then pruned, and not taken again inside it.
SKILL_SNAPSHOT_HOURS = 24
SKILL_SNAPSHOT_GAP_MINUTES = 30


def backups_dir(data_dir: Path) -> Path:
    folder = data_dir / "backups"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def backup_path(name: str, data_dir: Path) -> Path | None:
    """The file a backup's name stands for, or None when the name would
    reach outside `backups/`. The name comes from a request, so the check is
    on the real path (links followed), not on the spelling."""
    try:
        return paths.contained(backups_dir(data_dir), name)
    except paths.OutsideFolder:
        return None


def backup_files(data_dir: Path) -> list[Path]:
    """Every file in the backups folder that is actually a backup, newest first.

    **Zero bytes is not a backup, and saying otherwise is how a full disk
    becomes data loss.** Measured on a 80 MB tmpfs filled to 100%: `POST
    /backups` answered 507 (correctly), and left
    `memorymap-20260921-121338.db` behind at zero bytes, because the
    destination was opened by name and the copy then failed. A zero-byte file
    is a *valid empty SQLite database*: `PRAGMA integrity_check` on it
    returns "ok", so it listed as a backup, passed the restore guard, and
    restoring it would have replaced the notebook with nothing.
    `backup_now` no longer creates one (it copies to a temp name and renames
    only on success), and this filter is for the ones already sitting in
    people's folders from before that fix, and for anything else that
    truncates a file underneath us.
    """
    found = []
    for path in _snapshots(backups_dir(data_dir)):
        try:
            if path.stat().st_size > 0:
                found.append(path)
        except OSError:
            # Vanished between the glob and the stat, or unreadable: either
            # way it is not something a restore list should promise.
            continue
    return sorted(found, key=_newest_key, reverse=True)


def _newest_key(path: Path) -> tuple[str, int]:
    """Order by the name's stamp, then its same-second counter: by spelling,
    `...-051358.db` sorts after `...-051358-1.db` (a dot is after a dash),
    which put the older of two same-second backups first, and marked it
    "Latest"."""
    stem = path.name.removesuffix(".gz").removesuffix(".db")
    head, _, tail = stem.rpartition("-")
    if tail.isdigit() and len(tail) < 6 and head.count("-") == 2:
        return head, int(tail)
    return stem, 0


def _stamp_of(path: Path) -> str:
    """The moment in the name, `YYYYMMDD-HHMMSS`."""
    return _newest_key(path)[0].partition("-")[2]


def list_backups(data_dir: Path) -> list[dict]:
    """Newest first; the first is `latest`. `origin` and `checked` come from
    the record beside the file, empty and None for a backup taken before
    there were records."""
    entries = []
    for index, path in enumerate(backup_files(data_dir)):
        stat = path.stat()
        record = read_record(path)
        origin = str(record.get("origin") or "")
        entries.append(
            {
                "name": path.name,
                "size": stat.st_size,
                "created_at": datetime.fromtimestamp(
                    stat.st_mtime, tz=timezone.utc
                ).isoformat(),
                "latest": index == 0,
                "origin": origin,
                "origin_words": ORIGINS.get(origin, ""),
                "checked": True if record.get("checked") is True else None,
                #: Where the second copy went, or why it did not (Settings, Backups).
                "copied_to": str(record.get("copied_to") or ""),
                "copy_error": str(record.get("copy_error") or ""),
                #: The pictures, files and recordings it holds, None for one made when a backup had none.
                **_files_said(path, record),
            }
        )
    return entries


def _files_said(path: Path, record: dict) -> dict:
    if not kept_files.list_path(path).is_file():
        return {"files": None, "files_bytes": 0, "files_missing": 0}
    return {key: int(record.get(key) or 0) for key in ("files", "files_bytes", "files_missing")}




#: The tables a restore source must have to be a notebook (L-general-459).
NOTEBOOK_TABLES = frozenset({"users", "entries"})


def strip_leftovers(target: sqlite3.Connection) -> None:
    """Clean a fresh copy of the database before it leaves as a backup: the
    FTS merge above, then VACUUM, which rewrites the file from live rows only,
    so no freed page or stale cell carries a private note's old words
    (SEC-03). For notebooks whose notes went private before the live
    database was scrubbed on the spot; costs about one more copy."""
    optimize_fts(target)
    target.commit()
    target.execute("VACUUM")


def snapshot(db_path: Path, destination: Path) -> None:
    """A consistent, cleaned copy of the live database at `destination`:
    SQLite's backup API (which reads through the WAL, unlike a file copy),
    then `strip_leftovers`."""
    source = sqlite3.connect(db_path)
    try:
        target = sqlite3.connect(destination)
        try:
            source.backup(target)
            #: The copy inherits the live file's WAL mode from its header, so
            #: opening it (the check below, a restore, a second copy) would
            #: leave `-wal` and `-shm` files beside it. A backup is one file:
            #: back to the rollback journal before it is cleaned and closed.
            target.execute("PRAGMA journal_mode=DELETE")
            strip_leftovers(target)
        finally:
            target.close()
    finally:
        source.close()


def copy_dir(data_dir: Path) -> Path | None:
    """The folder each backup is copied to as well (`backup_copy_dir`, Settings,
    Backups), or None. Read from the settings file itself: this module sits
    below the app's config, and the callers are many (the daily backup, Back up
    now, the safety copies before a restore and an update)."""
    try:
        raw = json.loads((Path(data_dir) / "preferences.json").read_text(encoding="utf-8")).get("backup_copy_dir")
    except (OSError, ValueError, AttributeError):
        return None
    return Path(raw) if isinstance(raw, str) and raw.strip() else None


def _copy_aside(destination: Path, target: Path, keep: int) -> None:
    """Put a whole copy of this backup in `target`, then hold that folder to
    `keep` backups. Raises OSError with words a person can read; the caller
    turns that into a note on the backup, never a failed backup. The same
    `.partial` then rename as the backup itself, so a full drive leaves no file
    that looks like a backup."""
    if not target.is_dir():
        raise OSError(f"{target} is not there. Is the drive connected?")
    if not os.access(target, os.W_OK):
        raise OSError(f"{target} cannot be written to.")
    partial = target / f"{destination.name}.partial"
    try:
        private_copy(destination, partial)
        os.replace(partial, target / destination.name)
    except OSError as exc:
        partial.unlink(missing_ok=True)
        raise OSError(f"could not copy to {target}: {exc.strerror or exc}") from exc
    record = record_path(destination)
    if record.exists():
        private_copy(record, target / record.name)
    copies = sorted(
        (p for p in _snapshots(target) if p.is_file() and p.stat().st_size > 0), key=_newest_key, reverse=True
    )
    for old in past_keep(copies, keep):
        _delete(old)
    for kept in copies:
        make_private(kept)
        make_private(record_path(kept))
    try:
        kept_files.copy_to(destination, target)
    except OSError as exc:
        raise OSError(f"the notes were copied to {target}, but not every picture and file: {exc.strerror or exc}") from exc
    kept_files.sweep(target)


def _delete(path: Path) -> None:
    """A backup, its record and its list. The bytes only it named go with the next `sweep`."""
    path.unlink(missing_ok=True)
    forget_record(path)
    kept_files.forget(path)


@backup_turn.alone
def delete_backup(path: Path) -> None:
    """One backup gone, and every picture and file that only it held."""
    _delete(path)
    kept_files.sweep(path.parent)


class BackupStopped(Exception):  # noqa: N818  # a request honoured, not a fault
    """Stop was pressed between two steps of `backup_now`. Nothing of the
    backup is left: the partial file and a copy already renamed are deleted
    before this is raised, so a caller treats it as "no backup was made"."""


def _files_now(data_dir: Path, folder: Path, origin: str) -> kept_files.Files | None:
    """The pictures and files the notebook holds now, or None when this copy leaves them to the next one."""
    known = _last_files(data_dir)
    #: The copy before an update holds up the first screen: with no list to go by yet, reading every
    #: file is left to the daily backup of the same start (an update touches none of them).
    if known is None and origin == "update":
        return None
    return kept_files.collect(data_dir, folder, known or {})[0]


@backup_turn.alone
def backup_now(  # noqa: ANN001
    db_path: Path,
    data_dir: Path,
    keep: int = KEEP_BACKUPS,
    run=None,
    origin: str = "",
    should_stop: Callable[[], bool] | None = None,
) -> Path:
    """Take one consistent snapshot and prune old ones.

    `keep` was a hard-coded 10 until asked about directly ("backup retention
    should be a setting, backups accumulate with no cap the user can see or
    change"). The prune itself was never the gap, this function has called
    `_prune` on every backup since it was written, only that the number was
    fixed in code instead of being a preference. `keep` defaults to the old
    constant so a caller that never heard of the preference keeps behaving
    exactly as before.

    `should_stop` is asked between the steps (copy, check, second copy); when
    it says yes the half-made backup is deleted and `BackupStopped` is raised
    (L-world-class-29). A caller with no Stop button passes nothing.
    """

    def halt() -> None:
        if should_stop is not None and should_stop():
            raise BackupStopped("the backup was stopped")

    #: `run` is the `jobruns.Run` of the caller, when it has one: the steps
    #: and lines the Background tasks row shows while this works.
    run = run if run is not None else _NoRun()
    spare_room.check_backup(data_dir, Path(db_path).stat().st_size)
    keep = keep_when_making(origin, keep)
    aside = copy_dir(data_dir)
    run.plan(["Copy the database", "Check the copy", "Keep the pictures and files"] + (["Copy to your folder"] if aside else []) + ["Remove old backups"])
    run.say("Copying the database.")
    #: Before the database is copied and again after: a file deleted meanwhile is in the first list, one
    #: added meanwhile in the second, so whatever the copy names is held.
    folder = backups_dir(data_dir)
    files = _files_now(data_dir, folder, origin)
    newest = next(iter(backup_files(data_dir)), None)
    destination = _free_destination(folder, backup_age.next_stamp(_stamp_of(newest) if newest else ""))
    #: **The backup gets its name only once it is a whole backup.** Copying
    #: straight into `destination` means a copy that fails part-way (a full
    #: disk is the measured case) leaves a file named like a backup holding
    #: part of one, or none of one: see `backup_files` for what that costs.
    #: Same directory, so the rename is atomic and cannot itself run out of
    #: space; `.partial` is outside the `tessellate-*.db` glob, so a stray one
    #: is never listed, restored or counted against retention.
    plain = destination.with_suffix("").with_name(f"{destination.stem}.partial")
    partial = destination.with_name(f"{destination.name}.partial")
    try:
        snapshot(db_path, plain)
        halt()
        compress_file(plain, partial)
        plain.unlink(missing_ok=True)
        halt()
        os.replace(partial, destination)
        run.step(1)
        run.say("Checking the copy.")
        #: Every copy is checked now, not only one with a run to report to,
        #: so every row can say "checked" (INBOX 805).
        try:
            verify_copy(destination)
        except OSError:
            destination.unlink(missing_ok=True)
            raise
        run.step(2)
        halt()
        about = {} if files is None else _keep_files(destination, files, run)
        run.step(3)
        halt()
        more = _second_copy(destination, origin, aside, keep, run, about)
        write_record(destination, origin, checked=True, **about, **more)
    except BackupStopped:
        _discard_partial(plain)
        _discard_partial(partial)
        delete_backup(destination)
        raise
    except BaseException:
        _discard_partial(plain)
        _discard_partial(partial)
        if destination.exists() and not record_path(destination).exists():
            delete_backup(destination)  # it never got its list of files, so it is not a whole backup
        raise

    removed = prune(data_dir, keep)
    run.step(5 if aside else 4)
    run.say(f"Removed {removed} old backup{'' if removed == 1 else 's'}." if removed else "No old backups to remove.")
    return destination


def _last_files(data_dir: Path) -> kept_files.Files | None:
    """What the newest backup that has a list holds: a file unchanged since is not read again."""
    for path in backup_files(data_dir):
        try:
            files = kept_files.read_list(path)
        except (OSError, ValueError):
            continue
        if files is not None:
            return files
    return None


def _keep_files(destination: Path, files: kept_files.Files, run) -> dict[str, int]:  # noqa: ANN001
    """The files of the notebook as it was when the copy was made, listed beside it; what the record says of them."""
    run.say("Keeping the pictures, files and recordings.")
    late, missing = kept_files.collect(destination.parent.parent, destination.parent, files)
    files = {**files, **late}
    kept_files.write_list(destination, files)
    if missing:
        run.say(f"{missing} file{'' if missing == 1 else 's'} could not be kept with it.")
    return {"files": len(files), "files_bytes": kept_files.total_bytes(files), "files_missing": missing}


class _NoRun:
    """A run nobody is watching: every report is dropped."""

    def plan(self, steps) -> None:  # noqa: ANN001
        pass

    def say(self, line: str) -> None:
        pass

    def step(self, number: int) -> None:
        pass


def _snapshots(folder: Path, suffix: str = ".db") -> list[Path]:
    """Snapshots under either name: those made before the rename keep theirs."""
    found = [*folder.glob(f"tessellate-*{suffix}"), *folder.glob(f"memorymap-*{suffix}")]  # brand: keep
    if suffix == ".db":
        found += [*folder.glob("tessellate-*.db.gz"), *folder.glob("memorymap-*.db.gz")]  # brand: keep
    return found


def _free_destination(folder: Path, stamp: str) -> Path:
    """The backup's path, never one already taken: two backups in the same
    second (e.g. the pre-restore safety copy right after a manual one) must
    never overwrite each other."""
    destination = folder / f"tessellate-{stamp}.db.gz"
    counter = 1
    while destination.exists() or destination.with_suffix("").exists():
        destination = folder / f"tessellate-{stamp}-{counter}.db.gz"
        counter += 1
    return destination


def _second_copy(destination: Path, origin: str, aside, keep: int, run, about: dict) -> dict[str, str]:  # noqa: ANN001
    """The copy to the person's own folder, when one is set: what to record about it.
    A second copy that fails is a note on the backup, not a failed backup:
    the one in the data folder is whole and checked."""
    more: dict[str, str] = {}
    if aside is None:
        return more
    run.say(f"Copying to {aside}.")
    write_record(destination, origin, checked=True, **about)  # the record the copy carries
    try:
        _copy_aside(destination, aside, keep)
        more["copied_to"] = str(aside)
    except OSError as exc:
        logger.warning("the second copy of %s did not go to %s: %s", destination.name, aside, exc)
        more["copy_error"] = str(exc)
    run.step(4)
    run.say(f"Also copied to {aside}." if "copied_to" in more else f"Not copied: {more['copy_error']}")
    return more


def _discard_partial(partial: Path) -> None:
    """Remove what a failed copy left behind. Best-effort: never mask the real
    failure (out of space, usually) with the tidy-up that followed it."""
    for stray in (partial, Path(f"{partial}-wal"), Path(f"{partial}-shm")):
        try:
            stray.unlink(missing_ok=True)
        except OSError:
            pass  # best-effort, as above


def verify_copy(path: Path) -> None:
    """Open the finished copy and run SQLite's quick check, so a backup that
    cannot be read fails now rather than the day it is needed. Raises
    `OSError` (the caller already words that) when the copy is unreadable."""
    with readable(path) as plain:
        connection = open_file(plain)
        try:
            damage, _index = filecheck.check(connection)
        except sqlite3.DatabaseError as exc:
            raise OSError(0, _DAMAGED_READ) from exc
        finally:
            connection.close()
    if damage:
        raise OSError(0, "the backup did not pass its check")


#: The notebook file's check at start (WORLD_CLASS 25e), kept so the page can
#: ask for it without running it again. `quick_check` rather than the full
#: `integrity_check`: measured on a 5,000-note notebook (scripts/scale_test.py,
#: 6 MB), 30 ms against 55 ms; it reads every page and finds the damage a
#: crash or a bad disk leaves, and skips only matching index entries to rows,
#: which the one-click full check in Settings, Health still does.
#: Keyed by the file's path, so a second notebook in one process (the tests,
#: a restore) never reads another file's answer.
_boot_checks: dict[str, dict] = {}
_boot_check_lock = threading.Lock()


def check_at_boot(db_path: Path) -> dict:
    """Run the quick check once per process and keep its answer.

    Called by the start-up housekeeping and by `GET /backups/integrity`,
    whichever comes first; the second gets the kept answer. A file SQLite
    cannot open at all is a failed check too, never an exception."""
    key = str(Path(db_path).resolve())
    with _boot_check_lock:
        if key in _boot_checks:
            return dict(_boot_checks[key])
        started = time.perf_counter()
        index: list[str] = []
        try:
            connection = open_file(db_path)
            try:
                rows, index = filecheck.check(connection)
            finally:
                connection.close()
        except sqlite3.DatabaseError as exc:
            #: The driver's words stay in the log: the page gets a fixed
            #: sentence (the route returns this dict as it is).
            logger.error("the notebook file could not be read at start: %s", safe_value(str(exc)))
            rows = ["the file could not be read"]
        ok = not rows
        answer = _boot_checks[key] = {
            "check": "quick_check",
            "ok": ok,
            "result": "ok" if ok else "; ".join(rows)[:500],
            "ms": round((time.perf_counter() - started) * 1000, 1),
            "at": clock.utc().isoformat(),
            "index_ok": not index,
        }
        if not ok:
            logger.error("the notebook file failed its check at start: %s", safe_value(answer["result"]))
        return dict(answer)


#: What a start says once it has put the search index right, in one line.
INDEX_MENDED = "The search index was damaged, so Tessellate made it again from your notes. Nothing was lost."


def mend_at_boot(db_path: Path) -> bool:
    """The search index put right when the start's check named it, and the answer kept for the page. True when it was."""
    if check_at_boot(db_path)["index_ok"] or not filecheck.mend_file(db_path):
        return False
    logger.warning("%s", INDEX_MENDED)
    with _boot_check_lock:
        _boot_checks[str(Path(db_path).resolve())].update(index_ok=True, index_mended=INDEX_MENDED)
    return True


class DamagedNotebookError(RuntimeError):
    """The notebook file failed its check and the app could not open it."""


def damaged_notebook_words(db_path: Path, data_dir: Path) -> str:
    """What to do when the file cannot be opened at all, so the page that
    would show the notice never loads: said in the log and in the desktop
    launcher's loading window instead. Names the newest backup and the two
    sidecar files, which would replay the damaged file's pages onto a good
    copy if left beside it."""
    answer = check_at_boot(db_path)
    try:
        newest = (list_backups(data_dir) or [None])[0]
    except OSError:
        newest = None
    if newest is None:
        way_back = "There is no local backup; a full backup file saved elsewhere can be restored after a fresh start."
    else:
        way_back = (
            f"Restore the newest backup: with the app closed, move {db_path.name} and any "
            f"{db_path.name}-wal and {db_path.name}-shm beside it somewhere safe, then copy "
            f"{backups_dir(data_dir) / newest['name']}"
            + (f" (unzip it first) to {db_path}." if newest["name"].endswith(".gz") else f" to {db_path}.")
        )
    return f"Your notebook file is damaged and could not be opened ({answer['result']}). {way_back}"


def forget_boot_check(db_path: Path) -> None:
    """For a restore, which replaces the file the answer was about."""
    with _boot_check_lock:
        _boot_checks.pop(str(Path(db_path).resolve()), None)


@backup_turn.alone
def prune(data_dir: Path, keep: int = KEEP_BACKUPS) -> int:
    """Delete every backup past the newest `keep` (and, apart, a device's or a skill run's past
    their own count). Returns how many were
    removed, so a caller changing the limit can say how much that freed up
    rather than the user having to reload the list to find out."""
    _expire_skill_snapshots(data_dir)
    stale = past_keep(backup_files(data_dir), keep)
    for path in stale:
        _delete(path)
    _sweep_partials(data_dir)
    kept_files.sweep(backups_dir(data_dir))
    return len(stale)


def _expire_skill_snapshots(data_dir: Path) -> None:
    """A skill run's snapshot is a short-lived safety net: past its window it goes,
    and it never takes one of the regular backups' places for long. One dated in the future (a clock put back)
    has no age to go by, and may be the one just made: it stays."""
    for path in backup_files(data_dir):
        if read_record(path).get("origin") == "skill" and SKILL_SNAPSHOT_HOURS < age_hours(path) < math.inf:
            _delete(path)


def skill_snapshot(db_path: Path, data_dir: Path, keep: int = KEEP_BACKUPS) -> Path | None:
    """The silent copy before a skill run that can write (L-chat-832), or None when
    one younger than the gap exists or the copy failed: never an error for the run."""
    try:
        if not Path(db_path).exists():
            return None
        for path in backup_files(data_dir):
            if read_record(path).get("origin") == "skill" and age_hours(path) * 60 < SKILL_SNAPSHOT_GAP_MINUTES:
                return None
        return backup_now(db_path, data_dir, keep, origin="skill")
    except Exception:  # noqa: BLE001  # a snapshot is a courtesy; the run goes on without it
        logger.warning("skill snapshot skipped: the skill runs without one", exc_info=True)
        return None


#: How long a `.partial` has to sit there before it is assumed abandoned.
#: `backup_now` removes its own on any failure, so the only way one survives
#: is the process dying mid-copy (a kill, a power cut). An hour, rather than
#: "any that exist", because the startup backup and a click on Back up now
#: can overlap, and deleting a copy that is still being written would turn a
#: tidy-up into the bug it exists to prevent.
_PARTIAL_GRACE_SECONDS = 3600


def _sweep_partials(data_dir: Path) -> None:
    for path in [*_snapshots(backups_dir(data_dir), ".db.partial"), *_snapshots(backups_dir(data_dir), ".db.gz.partial")]:
        try:
            if age_hours(path) * 3600 > _PARTIAL_GRACE_SECONDS:
                path.unlink(missing_ok=True)
        except OSError:
            continue  # Tidying up is never worth an exception out of a backup.


def backup_is_due(db_path: Path, data_dir: Path) -> bool:
    """Whether the startup backup should run: there is a database, and no
    backup of the person's own newer than `BACKUP_EVERY_HOURS`. Split out so the caller can open
    the "last run" record only for a backup that is actually taken (INBOX
    438): a start that skips it is not a run."""
    if not db_path.exists():
        return False
    newest = next(iter(own(backup_files(data_dir))), None)
    return newest is None or age_hours(newest) >= BACKUP_EVERY_HOURS


logger = logging.getLogger(__name__)

#: What the person reads when a backup fails its integrity check; the check's
#: own output goes to the log, where it can be of use to somebody who can act
#: on it.
DAMAGED_BACKUP = "That backup is damaged, so it was not restored. Your current notes have not been touched."


def restore_backup(name: str, db_path: Path, data_dir: Path, keep: int = KEEP_BACKUPS) -> dict:
    """Replace the live database with a backup, and put back the pictures, files and
    recordings it names. A file the notebook has and the backup does not is left where it is.
    Returns `files` (how many were put back), `missing` (how many are nowhere to be found) and
    `waiting` (how many the next start puts back: another program holds them open).

    The caller MUST dispose every open engine first and rebuild it after
    (deps.reload_db does both). A safety snapshot of the current state is
    taken before overwriting, so even a restore is undoable."""
    source_path = backup_path(name, data_dir)
    if source_path is None or not source_path.is_file():
        raise FileNotFoundError("That backup could not be found.")
    missing: list[str] = []
    ready: list[tuple[Path, Path]] = []
    with kept_files.staging(data_dir, db_path) as held:

        def prepare(copy: Path) -> list[tuple[Path, Path]]:
            found, lost = kept_files.sources(source_path, copy, data_dir)
            staged, damaged = kept_files.stage(found, data_dir, held)
            missing.extend([*lost, *damaged])
            ready.extend(staged)
            return staged

        with kept_files.past_the_swap(held, db_path):
            restore_file(source_path, db_path, data_dir, keep, label=name, prepare=prepare, held=held)
        placed, waiting = kept_files.place(ready)
    return {"files": placed, "missing": len(missing), "waiting": waiting}


def _copy_source(source_path: Path, tmp_path: Path, name: str) -> None:
    """Copy a backup (plain or gzip) into the restore temp file; bytes that are
    not a database raise `ValueError(DAMAGED_BACKUP)`, plain or gzip (L-general-1891)."""
    try:
        #: Read-only, so a missing source is an error rather than a new
        #: empty database created in the backups folder (L-general-446).
        with (
            readable(source_path) as plain,
            contextlib.closing(open_file(plain)) as source,
            contextlib.closing(sqlite3.connect(tmp_path)) as target,
        ):
            source.backup(target)
    except sqlite3.DatabaseError as exc:
        #: Bytes that are not a database are a damaged backup.
        logger.warning("Backup %s is not a readable database: %s", safe_value(name, 120), exc)
        raise ValueError(DAMAGED_BACKUP) from exc
    except OSError as exc:
        #: A gzip that will not unpack is a damaged backup, the same words.
        if exc.args[:2] == (0, _DAMAGED_READ):
            logger.warning("Backup %s could not be unpacked: %s", safe_value(name, 120), exc)
            raise ValueError(DAMAGED_BACKUP) from exc
        raise


def _keep_current(db_path: Path, data_dir: Path, keep: int) -> Path | None:
    """The safety copy of the live notebook before a restore replaces it. **One
    too damaged to copy is kept as it is, not a reason to refuse**: the start's
    notice sends the person to a good backup, and every restore ended in an
    error because this copy could not be made. Any other failure (a full disk)
    still stops the restore. Answers the copy, or None for a notebook too damaged to copy."""
    try:
        safety = backup_now(db_path, data_dir, keep, origin="restore")
        #: Into the file itself, so a kill after the caller drops the `-wal`
        #: and before its rename leaves every word in the notebook still live.
        with contextlib.closing(sqlite3.connect(db_path, timeout=5)) as live:
            #: Held up by another connection it answers busy and raises nothing.
            if live.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0]:
                raise ValueError("The notebook was busy, so nothing was changed. Try again.")
        return safety
    except (sqlite3.DatabaseError, OSError):
        forget_boot_check(db_path)
        if check_at_boot(db_path)["ok"]:
            raise
        kept = set_aside_database(db_path)
        logger.warning("the notebook file was damaged, so it was kept as %s when a backup was restored", kept.name)
        return None


NEWER_BACKUP = (
    "That backup is from a newer Tessellate, which this version cannot read. Your notebook was not changed. "
    "Install the newest version, then choose the backup again."
)


def _refuse_unusable(tmp_path: Path, name: str) -> None:
    """Raise `ValueError` for a copy that is damaged, empty or no notebook, before it can replace one."""
    with contextlib.closing(sqlite3.connect(tmp_path)) as checker:
        try:
            damage, index = filecheck.check(checker, full=True)
            if index and not damage:
                filecheck.mend_index(checker)
        except sqlite3.DatabaseError as exc:
            # Some corruption fails inside the check itself rather than
            # coming back as a non-"ok" row; both mean the same thing.
            logger.warning("Backup %s failed its integrity check: %s", safe_value(name, 120), exc)
            raise ValueError(DAMAGED_BACKUP) from exc
    if damage:
        logger.warning("Backup %s failed its integrity check: %s", safe_value(name, 120), damage)
        raise ValueError(DAMAGED_BACKUP)
    #: **"ok" is not the same as "has anything in it."** An empty file is a valid SQLite database with no
    #: tables and passes the check above; restoring one replaces the notebook with nothing. A real backup
    #: always has tables, so a count of zero is the one unambiguous "this is not a notebook" test here.
    with contextlib.closing(sqlite3.connect(tmp_path)) as checker:
        names = {row[0] for row in checker.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    #: Any SQLite file with a table passed here once (L-general-459);
    #: every notebook since the first release has these two.
    if names and not NOTEBOOK_TABLES <= names:
        raise ValueError("That file is a database, but not a Tessellate notebook, so it was not restored.")
    if not names:
        raise ValueError(
            "That backup is empty, so restoring it would replace your "
            "notebook with nothing. A full disk, or an export from version 0.3, "
            "can leave one like this. Choose another backup."
        )
    if newer_notebook.unreadable(tmp_path):
        raise ValueError(NEWER_BACKUP)


def restore_file(
    source_path: Path,
    db_path: Path,
    data_dir: Path,
    keep: int = KEEP_BACKUPS,
    label: str | None = None,
    prepare: Callable[[Path], list[tuple[Path, Path]]] | None = None,
    held: Path | None = None,
) -> None:
    """`restore_backup` for a database file wherever it is (a backup's own,
    or one unpacked from an imported zip): the same safety snapshot, the same
    check on a temp copy before the atomic swap.

    `prepare` gets the checked copy and answers the files the caller puts in place after the
    swap; `held` is the folder they wait in, where the promise to finish is written."""
    name = label or source_path.name

    # Restore into a temp file that sits beside db_path (same filesystem, so
    # the os.replace below is atomic) instead of streaming pages straight
    # into memorymap.db: a crash mid-copy used to be able to leave the live
    # database half-written, with the pre-restore safety copy above as the
    # only way back. The integrity check runs BEFORE the replace, not after:
    # once the temp file has been renamed onto db_path it *is* the live
    # database, so checking it then would only confirm damage already done.
    # Checking first catches a corrupt backup while it is still a throwaway
    # temp file nobody depends on.
    tmp_path = db_path.with_name(f"{db_path.name}.restore-tmp")
    try:
        _copy_source(source_path, tmp_path, name)

        _refuse_unusable(tmp_path, name)

        #: The pre-restore safety copy is taken only now, after the source
        #: is copied and checked: taken first, its prune deleted the very
        #: backup being restored when that was the oldest one at the
        #: retention count (L-general-446).
        #: The files too are ready before it, for the same reason: its prune may clear the ones only
        #: the backup being restored names.
        staged = prepare(tmp_path) if prepare else []
        if db_path.exists():
            safety = _keep_current(db_path, data_dir, keep)
            if safety is not None:
                kept_files.refuse_unkept(staged, safety, data_dir)
        if held is not None:
            kept_files.promise(staged, held, data_dir, tmp_path)
        # The database runs in WAL mode (database.py), so db_path may still
        # have a -wal/-shm pair from before the restore, holding frames for
        # the database about to be replaced. Left in place they would be
        # replayed onto the new file on its first connection, quietly
        # bringing back rows the restore was meant to remove. They go before
        # the swap, not after it, so a crash between the two never pairs the
        # restored file with the old WAL (L-general-455). The temp file's
        # own sidecars are cleaned up the same way.
        database_ids.keep_ahead(db_path, tmp_path)
        for stale in (db_path, tmp_path):
            Path(f"{stale}-wal").unlink(missing_ok=True)
            Path(f"{stale}-shm").unlink(missing_ok=True)
        os.replace(tmp_path, db_path)
        # The start-up answer was about the file just replaced; the restored
        # copy passed its own check above, so the notice must not outlive it.
        forget_boot_check(db_path)
    except Exception:
        Path(tmp_path).unlink(missing_ok=True)
        Path(f"{tmp_path}-wal").unlink(missing_ok=True)
        Path(f"{tmp_path}-shm").unlink(missing_ok=True)
        raise
