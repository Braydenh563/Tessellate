"""The data folder's self-check: what the app does when files under it are gone.

The owner, 2026-11-03 (INBOX 1573): "if the user deletes any files or folders
from their data folder, can the app automatically handle that?? like make
replacements, be able to reimplement backups". Measured first, by deleting
each path in a scratch copy and starting the server: a missing database, or
a missing `-wal` beside a main file that never had its log folded in, started
a blank notebook with the backups unmentioned; a damaged database stopped the
server; an unreadable `preferences.json` stopped it too; a missing attached
file was a 404 nobody listed. Folders the app owns were already made again on
first use, and a missing backups folder already got a fresh backup at start.

Each kind of path has one answer, and only the last deletes anything:

- recreate: a folder the app owns (`OWNED_FOLDERS`) is made again, empty;
- set aside: a file the app cannot read (the database, `preferences.json`) is
  renamed beside itself, kept byte for byte, and the app starts without it;
- offer: a notebook with no account while a backup holds notes is offered
  that backup on the lock screen (`restore_offer`), the person's choice;
- report: a note whose attached file is gone is listed (`missing_files`);
- remove: on Check and repair only, a recording's audio or a note's attached
  file that no row names (`stray_files`: a kill between the file and its row,
  a space purge before L-world-class-938) goes: nobody can open or remove it
  in the app, and it may be private. Into the undo bin first, where a backup
  restored within its days finds it: after a restore the files of everything
  newer are named by no row either. One older than the notebook itself is
  only reported: a new database beside an old folder names none of them, and
  they may be all that is left. A picture is left: a note can still show one
  by its address alone.

Everything derived (the search index and the vectors live in the database;
board thumbnails, the compressed page cache and the window's profile are
made again on first use) needs nothing here.

Cheap by design: one `stat` per owned folder and one directory listing per
file folder, never a walk; measured in `tests/test_data_dir_selfcheck.py`.
"""

from __future__ import annotations

import logging
import os
import re
import sqlite3
import threading
import time
from datetime import datetime
from pathlib import Path

from tessellate.core import clock, first_line, sync_state
from tessellate.core.aside import set_aside_database

logger = logging.getLogger("tessellate.selfcheck")

#: The folders a notebook keeps whether or not anything is in them yet.
OWNED_FOLDERS = ("uploads", "media", "backups")

#: How many missing files the report names; the count is always whole.
MISSING_LISTED = 50

_lock = threading.Lock()
#: What was set aside or made again during this start, before the check ran
#: (the preferences are read, and the database opened, before it can).
_noted: list[str] = []
#: The database file's state when this process first looked at it.
_start: dict[str, object] = {}
_last: dict = {}
_offers: dict[str, dict | None] = {}


def _now() -> datetime:
    """The clock, one seam for the tests' fixed one."""
    return clock.utc()


def note(line: str) -> None:
    """Something repaired before the check could run, said in its report."""
    with _lock:
        if line not in _noted:
            _noted.append(line)
    logger.warning("%s", line)


def reset_for_tests() -> None:
    with _lock:
        _noted.clear()
        _start.clear()
        _last.clear()
        _offers.clear()


def observe_folders(data_dir: Path) -> None:
    """The owned folders missing before anything made them again (the
    settings make `uploads`, a backup listing makes `backups`), so the
    report can say so."""
    with _lock:
        _start.setdefault("folders_missing", [n for n in OWNED_FOLDERS if not (Path(data_dir) / n).exists()])


def observe_start(db_path: Path) -> None:
    """Whether the database file was there before anything opened it."""
    with _lock:
        _start.setdefault("db_missing", not Path(db_path).exists())


def set_aside_damaged_database(db_path: Path) -> Path:
    """A database SQLite cannot open, with a backup to go back to: kept
    aside with its two sidecars (left beside a good copy they would replay
    the damaged pages onto it), so the app can start and offer the backup."""
    kept = set_aside_database(Path(db_path))
    with _lock:
        _start["damaged_kept_as"] = kept.name
    note(f"The notebook file could not be opened, so it was kept as {kept.name} and a new one started.")
    return kept


def recreate_folders(data_dir: Path, in_use: dict[str, bool] | None = None) -> list[str]:
    """Each owned folder made again when it is missing. A file standing
    where a folder should be is the person's, so it is reported, not moved.

    A remade folder is said only when the notebook had something in it
    (`in_use`, by folder name): `media` is made on the first picture, so a
    new notebook without one was told its media folder had gone (measured)."""
    lines = []
    with _lock:
        #: Said once: a later check from Settings does not repeat the start's.
        gone = _start.get("folders_missing") or []
        _start["folders_missing"] = []
    in_use = in_use if in_use is not None else {name: True for name in OWNED_FOLDERS}
    for name in OWNED_FOLDERS:
        folder = Path(data_dir) / name
        if folder.is_dir():
            if name in gone and in_use.get(name):
                lines.append(f"The {name} folder was missing and was made again, empty.")
            continue
        if folder.exists():
            lines.append(f"{name} is a file, not a folder: move it, and the folder is made at the next start.")
            continue
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            lines.append(f"The {name} folder could not be made: {exc.strerror or 'the disk refused'}.")
            continue
        if in_use.get(name):
            lines.append(f"The {name} folder was missing and was made again, empty.")
    return lines


def _in_use(session) -> dict[str, bool]:  # noqa: ANN001
    """Which owned folders this notebook has put something in."""
    from sqlalchemy import exists, select

    from tessellate.core.database import Attachment, Entry, MediaUpload

    def has(model) -> bool:  # noqa: ANN001
        return bool(session.scalar(select(exists().where(model.id.is_not(None)))))

    return {"uploads": has(Attachment), "media": has(MediaUpload), "backups": has(Entry)}


def _names(folder: Path) -> set[str] | None:
    try:
        with os.scandir(folder) as found:
            return {item.name for item in found}
    except OSError:
        return None


def _title(content: str | None, private: bool) -> str:
    if private:
        return "A private note"
    first = first_line.of(content)
    return (first[:60] + "…") if len(first) > 60 else (first or "Untitled note")


def missing_files(session, data_dir: Path) -> dict:  # noqa: ANN001  # an SQLAlchemy session
    """Attached files and pictures the database names and the disk lacks.

    Two queries and two directory listings, compared as sets, so the cost is
    the folders' size, not a `stat` per row."""
    from sqlalchemy import select

    from tessellate.core.database import Attachment, Entry, MediaUpload

    found: list[dict] = []
    uploads = _names(Path(data_dir) / "uploads") or set()
    rows = session.execute(
        select(Attachment.id, Attachment.entry_id, Attachment.filename, Attachment.stored_name, Entry.content, Entry.is_private)
        .join(Entry, Entry.id == Attachment.entry_id)
        .where(Entry.is_deleted == False)  # noqa: E712
        .order_by(Attachment.id)
    ).all()
    for attachment_id, entry_id, filename, stored, content, private in rows:
        if stored not in uploads:
            found.append({
                "kind": "attachment", "id": attachment_id, "entry_id": entry_id,
                "filename": filename, "note": _title(content, bool(private)),
            })
    media = _names(Path(data_dir) / "media") or set()
    coming = sync_state.coming(Path(data_dir), "media")  # the next sync brings those
    for media_id, filename, original in session.execute(
        select(MediaUpload.id, MediaUpload.filename, MediaUpload.original_name).order_by(MediaUpload.id)
    ).all():
        if filename not in media and media_id not in coming:
            found.append({"kind": "media", "id": media_id, "entry_id": None, "filename": original or filename, "note": ""})
    return {"count": len(found), "items": found[:MISSING_LISTED]}


#: A file this young may be one whose row is still being written (the bytes
#: go down before the row), so it is left alone.
STRAY_AGE_S = 3600


def stray_files(session, data_dir: Path, stash) -> dict[str, int]:  # noqa: ANN001  # an SQLAlchemy session, `undo_bin.stash`
    """Bin the files under `recordings/` and `uploads/` that no row names
    (binned rows included), older than `STRAY_AGE_S`; answers how many of each,
    and how many were `left` as older than this notebook."""
    from tessellate.core.database import Attachment, Recording

    data_dir = Path(data_dir)
    #: None: one could not be read, so what it names is not known and nothing goes.
    aside = _named_by_notebooks_aside(data_dir / Path(session.get_bind().url.database or "").name)
    if aside is None:
        return {}
    strays = {
        "recording": _strays(session, data_dir / "recordings", Recording.filename, aside),
        "attached": _strays(session, data_dir / "uploads", Attachment.stored_name, aside),
    }
    begun = _begun(session)
    counts = {"left": sum(at < begun for found in strays.values() for at in found.values())}
    for kind, found in strays.items():
        counts[kind] = sum(_bin(data_dir, path, stash) for path, at in found.items() if at >= begun)
    return counts


def _begun(session) -> float:  # noqa: ANN001
    """When this notebook was made: its account, or with none its first note or recording; later than any file with none of them."""
    from sqlalchemy import func, select

    from tessellate.core.database import Entry, Recording, User

    for table in (User, Entry, Recording):
        column = table.__table__.c.created_at
        made = session.connection().execute(select(func.min(column))).scalar()
        if made is not None:
            return clock.aware_utc(made).timestamp()
    return float("inf")


def _bin(data_dir: Path, path: Path, stash) -> bool:  # noqa: ANN001
    """`path` out of its folder and into the undo bin, whose days it is kept; `backup_files` looks there on a restore."""
    try:
        stash(data_dir, "stray", {"path": f"{path.parent.name}/{path.name}"}, {path.name: path})
        path.unlink()
    except OSError:
        return False  # a stuck file is reported again next time
    return True


def _named_by_notebooks_aside(notebook: Path) -> set[str] | None:
    """The files named by the notebooks kept beside this one (`core/aside.py`: a damaged one, an older version's):
    their notes can still be brought back, and these folders hold the only copy of what was attached to them."""
    from tessellate.core import aside, backup_files

    named: set[str] = set()
    for kept in aside.kept_beside(notebook):
        try:
            named |= backup_files.named_by(kept, whole=True)
        except sqlite3.Error:
            logger.warning("%s could not be read, so files no note names are left", kept.name)
            return None
    return named


def _strays(session, folder: Path, column, aside: set[str]) -> dict[Path, float]:  # noqa: ANN001
    """The old files of `folder` that nothing names, and when each was written."""
    from sqlalchemy import select

    found = _names(folder)
    if not found:
        return {}
    # On the connection, not the session: a session's reads leave out the bin, a locked private
    # space and a space hidden from All spaces, and every file of those looked like nobody's.
    table = column.property.columns[0]
    named = {Path(name).name for (name,) in session.connection().execute(select(table)) if name}
    named |= {Path(name).name for name in aside if name.startswith(f"{folder.name}/")}
    return _old([folder / name for name in found - named])


def _old(paths) -> dict[Path, float]:  # noqa: ANN001
    """The files among `paths` older than `STRAY_AGE_S`, and when each was written."""
    cutoff = _now().timestamp() - STRAY_AGE_S
    old: dict[Path, float] = {}
    for path in paths:
        try:
            if path.is_file() and not path.is_symlink() and (at := path.stat().st_mtime) < cutoff:
                old[path] = at
        except OSError:
            continue
    return old


def _remove_old(paths) -> int:  # noqa: ANN001
    """The files among `paths` older than `STRAY_AGE_S`, deleted; how many went."""
    removed = 0
    for path in _old(paths):
        try:
            path.unlink()
            removed += 1
        except OSError:
            continue  # a stuck file is reported again next time
    return removed


#: What a kill leaves of a file being saved: `atomic_io`'s `.<name>.<random>.tmp`, and the writers with a fixed name.
_SCRATCH = re.compile(r"\.[^/]+\.\w{8}\.tmp|(reminder_token\.key|kept-words|chat_undo\.json)\.tmp")
#: Folders only the app writes in, where any `.tmp` is one.
_SCRATCH_FOLDERS = ("adapt", "secrets")


def sweep_scratch(data_dir: Path) -> int:
    """At the start: half-saved files a kill left (a setting, a key, the sync's
    record), and the clean copy a cut-short rewrite made of the notebook
    (`backup_tidy`), which is a second notebook in the open."""
    data_dir = Path(data_dir)
    for copy in data_dir.glob("tessellate.db.partial*"):
        copy.unlink(missing_ok=True)  # this step runs before the rewrite, on the same thread
    left = [data_dir / name for name in _names(data_dir) or () if _SCRATCH.fullmatch(name)]
    for folder in _SCRATCH_FOLDERS:
        left += (data_dir / folder).glob("*.tmp")
    return _remove_old(left)


def run(config, session, sweep=None) -> dict:  # noqa: ANN001  # ConfigManager, SQLAlchemy session
    """The check, once at start and again from Settings, About, Health. Only
    the person's own press removes stray files (`sweep`: `undo_bin.stash`, which this module cannot import): the start
    stays one listing per file folder and deletes nothing."""
    started = time.perf_counter()
    data_dir = Path(config.data_dir)
    try:
        in_use = _in_use(session)
    except Exception:  # noqa: BLE001  # unknown means say it
        in_use = None
    repaired = recreate_folders(data_dir, in_use)
    for line in repaired:
        logger.warning("%s", line)
    try:
        missing = missing_files(session, data_dir)
    except Exception:  # noqa: BLE001  # the check reports; it never stops the start
        logger.warning("the attached files could not be checked", exc_info=True)
        missing = {"count": 0, "items": []}
    if missing["count"]:
        logger.warning("%d attached file(s) are missing from the data folder", missing["count"])
    try:
        strays = stray_files(session, data_dir, sweep) if sweep else {}
    except Exception:  # noqa: BLE001  # the check reports; it never stops the start
        logger.warning("the files no row names could not be checked", exc_info=True)
        strays = {}
    if left := strays.pop("left", 0):
        repaired.append(f"Left {left} {'file' if left == 1 else 'files'} from before this notebook was made where {'it is' if left == 1 else 'they are'}.")
    for kind, count in strays.items():
        if count:
            owner = "recording" if kind == "recording" else "note"
            repaired.append(f"Removed {count} {kind} {'file' if count == 1 else 'files'} that no {owner} named.")
    with _lock:
        report = {
            "at": _now().isoformat(),
            "ms": round((time.perf_counter() - started) * 1000, 1),
            "repaired": list(_noted) + repaired,
            "missing_files": missing,
        }
        report["ok"] = not report["repaired"] and not missing["count"]
        _last.clear()
        _last.update(report)
    return dict(report)


def last_report() -> dict:
    with _lock:
        return dict(_last)


def forget_offer() -> None:
    """For a restore or a new account: the next look asks again."""
    with _lock:
        _offers.clear()


def restore_offer(db_path: Path, data_dir: Path, has_user: bool) -> dict | None:
    """The newest backup that holds notes, offered when this notebook has no
    account: the database was deleted, damaged, or its log lost. Never taken
    without the person: the lock screen asks (`POST /backups/restore`).

    Kept per process: the lock screen asks for it more than once, and each
    look opens backup files."""
    if has_user:
        return None
    key = str(Path(db_path).resolve())
    with _lock:
        if key in _offers:
            return _offers[key]
    from tessellate.core import backup, backup_read

    offer = None
    try:
        candidates = backup.list_backups(Path(data_dir))[:5]
    except OSError:
        candidates = []
    for row in candidates:
        path = backup.backup_path(row["name"], Path(data_dir))
        counts = backup_read.notebook_counts(path) if path is not None else None
        if counts and (counts["notes"] or counts["documents"]):
            with _lock:
                kept = str(_start.get("damaged_kept_as", ""))
                missing = bool(_start.get("db_missing"))
            offer = {
                "name": row["name"],
                "created_at": row.get("created_at", ""),
                "notes": counts["notes"],
                "documents": counts["documents"],
                "reason": "damaged" if kept else ("missing" if missing else "empty"),
                "kept_as": kept,
            }
            break
    with _lock:
        _offers[key] = offer
    return offer
