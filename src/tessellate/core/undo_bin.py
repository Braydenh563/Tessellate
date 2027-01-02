"""The undo bin: what a delete took with it, kept so Undo can put it back.

INBOX 898 ("make sure that the undo and redo are properly and completely
universal"). Notes, documents, reminders and boards already have a soft delete
and a restore route. A file, a picture, a past question, a learned fact and a
board library did not: the row (and the bytes) were gone for good, so the
browser had nothing to undo with.

A delete route calls `stash` before it removes anything and returns the
token; the matching `POST .../restore` calls `take` with it. Nothing here
knows about a table: the caller hands over a plain dict (rows go through
`row_dict`) and the files it wants kept, and gets the same back.

Kept on disk under `<data dir>/undo-bin/<token>/`, so a restart does not
lose the way back, and pruned by age (`KEEP_DAYS`) when something is stashed
(every ten minutes at most); a picture or a file is the bin's (`core/file_bin.py`) and stays as
long as a binned note does. The folder is part of a backup, as a binned note is (`core/backup_files.py`). A token is an unguessable hex string and is checked as one before it
names a path.
"""

from __future__ import annotations

import base64
import json
import os
import re
import shutil
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from fastapi import HTTPException

from tessellate.core import clock, limits, paths

FOLDER = "undo-bin"
#: How long a deleted thing can still be brought back. Long enough for a
#: session kept open over a weekend, short enough that the bin never becomes a
#: second copy of the notebook.
KEEP_DAYS = limits.UNDO_KEEP_DAYS
_TOKEN = re.compile(r"^[0-9a-f]{32}$")
#: The kinds listed in the Library's bin, which keeps them (`core/file_bin.py`).
FILE_KINDS = ("media", "attachment")


@dataclass(frozen=True)
class Stash:
    """One stash as it is on disk."""

    token: str
    kind: str
    payload: dict[str, Any]
    at: datetime
    folder: Path


def stashes(data_dir: Path) -> Iterator[Stash]:
    """Every readable stash. One a killed delete left half written is skipped."""
    root = _root(data_dir)
    for folder in root.iterdir() if root.is_dir() else ():
        record = folder / "stash.json"
        try:
            if not _TOKEN.match(folder.name):
                continue
            data = json.loads(record.read_text(encoding="utf-8"))
            stamp = data.get("at")  # a stash from before 2026-12-22 has none
            at = datetime.fromisoformat(stamp) if stamp else datetime.fromtimestamp(record.stat().st_mtime, timezone.utc)
            yield Stash(folder.name, data["kind"], data["payload"], at, folder)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue


def _root(data_dir: Path) -> Path:
    return Path(data_dir) / FOLDER


def _folder(data_dir: Path, token: str) -> Path:
    if not isinstance(token, str) or not _TOKEN.match(token):
        raise HTTPException(status_code=404, detail="That can no longer be put back.")
    try:
        return paths.contained(_root(data_dir), token)
    except paths.OutsideFolder:
        raise HTTPException(status_code=404, detail="That can no longer be put back.") from None


def folder_of(data_dir: Path, token: str) -> Path:
    """Where a stash is, for a caller that drops it with its commit (`core/file_drop.py`)."""
    return _folder(data_dir, token)


def _clock_believed() -> bool:
    from tessellate.core import clock_sight, deps  # the database imports this module's callers

    db = deps.peek_db()
    if db is None:
        return True
    with db.session() as session:
        return clock_sight.believable(session)


#: When each folder's old stashes were last cleared: reading every stash at each delete made 800 of them take 20 s.
_pruned: dict[Path, datetime] = {}
_PRUNE_EVERY = timedelta(minutes=10)


def _prune_due(data_dir: Path) -> None:
    now, last = clock.utc(), _pruned.get(data_dir)
    if last is None or not timedelta(0) <= now - last < _PRUNE_EVERY:
        _pruned[data_dir] = now
        prune(data_dir)


def prune(data_dir: Path, days: int = KEEP_DAYS) -> int:
    """Remove stashes older than `days`, the bin's files apart. Returns how many went.
    None go while the clock may be wrong (`clock_sight`): one years ahead took every way back at the next delete."""
    if not _clock_believed():
        return 0
    cutoff = clock.utc() - timedelta(days=days)
    old = [s.folder for s in stashes(data_dir) if s.kind not in FILE_KINDS and s.at < cutoff]
    for folder in old:
        shutil.rmtree(folder, ignore_errors=True)
    return len(old)


def empty(data_dir: Path) -> None:
    """Every stash gone: the notebook was emptied, the bin included."""
    shutil.rmtree(_root(data_dir), ignore_errors=True)


def stash(
    data_dir: Path,
    kind: str,
    payload: dict[str, Any],
    files: dict[str, Path] | None = None,
) -> str:
    """Keep `payload` (JSON-safe) and a second name for each of `files` (`{name: path}`) in the bin.

    The file itself stays where it is: the caller drops it once the delete
    commits (`core/file_drop.py`), so a delete that fails has lost nothing.
    A file that is not there is skipped, so a row whose bytes were already
    lost can still be put back as a row. Returns the token.
    """
    _prune_due(data_dir)
    token = uuid.uuid4().hex
    folder = _folder(data_dir, token)
    folder.mkdir(parents=True, exist_ok=True)
    kept: list[str] = []
    for name, source in (files or {}).items():
        source = Path(source)
        if not source.is_file():
            continue
        held = folder / f"file-{len(kept)}"
        try:
            os.link(source, held)
        except OSError:  # a disk without links (FAT, some network folders)
            shutil.copy2(source, held)
        kept.append(name)
    (folder / "stash.json").write_text(
        json.dumps({"kind": kind, "at": clock.utc().isoformat(), "payload": payload, "files": kept}), encoding="utf-8"
    )
    return token


def take(data_dir: Path, kind: str, token: str) -> tuple[dict[str, Any], dict[str, Path]]:
    """The payload and the kept files (`{name: path in the bin}`) for `token`.

    Raises 404 for a token that is unknown, expired or of another kind. The
    caller moves the files back, then calls `finish`.
    """
    folder = _folder(data_dir, token)
    try:
        data = json.loads((folder / "stash.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):  # gone, or damaged on the disk
        data = None
    if not isinstance(data, dict) or data.get("kind") != kind or "payload" not in data:
        raise HTTPException(status_code=404, detail="That can no longer be put back.")
    files = {name: folder / f"file-{i}" for i, name in enumerate(data.get("files", []))}
    return data["payload"], files


def holds(data_dir: Path, token: str) -> bool:
    """Whether a stash is still there to be put back."""
    try:
        return (_folder(data_dir, token) / "stash.json").is_file()
    except HTTPException:
        return False


def rewrite(stash: Stash) -> None:
    """Save a stash whose payload was changed, whole or not at all."""
    record = stash.folder / "stash.json"
    data = json.loads(record.read_text(encoding="utf-8")) | {"payload": stash.payload, "at": stash.at.isoformat()}
    part = record.with_suffix(".part")
    part.write_text(json.dumps(data), encoding="utf-8")
    os.replace(part, record)


def put_back(source: Path | None, dest: Path) -> bool:
    """The kept bytes at `dest` again. The stash keeps its own copy until
    `finish`, so a restore that fails after this can be tried again. Whether it put them there."""
    if source is None or not source.is_file() or dest.exists():
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(source, dest)
    except OSError:  # a disk without links: whole or not at all
        part = dest.with_name(f"{dest.name}.part")
        try:
            shutil.copy2(source, part)
            os.replace(part, dest)
        finally:
            part.unlink(missing_ok=True)
    return True


def finish(data_dir: Path, token: str) -> None:
    """Drop a stash that has been put back, or deleted for good."""
    shutil.rmtree(_folder(data_dir, token), ignore_errors=True)


def _plain(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return {"$dt": value.isoformat()}
    if isinstance(value, (bytes, bytearray)):
        return {"$b64": base64.b64encode(bytes(value)).decode("ascii")}
    return value


def _back(value: Any) -> Any:
    if isinstance(value, dict) and "$dt" in value:
        return datetime.fromisoformat(value["$dt"])
    if isinstance(value, dict) and "$b64" in value:
        return base64.b64decode(value["$b64"])
    return value


def row_dict(row: Any) -> dict[str, Any]:
    """Every column of an ORM row as JSON-safe values (datetimes and bytes tagged).

    A row whose owner is private keeps its sealed columns sealed in the bin (L-general-785): the row is read
    decrypted, so they are encrypted again here, and a restore writes them back as the ciphertext they are."""
    from tessellate.core import crypto, vault

    from sqlalchemy import inspect  # here, not at the top: `core/limits.py` reads KEEP_DAYS on an answer with no database

    values = {c.key: _plain(getattr(row, c.key)) for c in inspect(type(row)).mapper.column_attrs}
    for name in _sealed_names(row):
        if isinstance(values.get(name), str) and values[name]:
            values[name] = crypto.encrypt(vault.key(), values[name])
    return values


def _sealed_names(row: Any) -> tuple[str, ...]:
    """The columns of `row` that are sealed at rest, when its owner is private and the vault is open."""
    from sqlalchemy.orm import object_session

    from tessellate.core import database, vault

    names = database._SEALED_COLUMNS.get(type(row), ())  # noqa: SLF001
    session = object_session(row)
    if not names or session is None or vault.key() is None:
        return ()
    return names if database._sealed_owner_private(session, row) else ()  # noqa: SLF001


def row_from(model: type, data: dict[str, Any], *, keep_id: bool = True) -> Any:
    """A new `model` row from `row_dict` output; `keep_id=False` lets the table pick an id."""
    from sqlalchemy import inspect

    columns = {c.key for c in inspect(model).mapper.column_attrs}
    values = {k: _back(v) for k, v in data.items() if k in columns}
    if not keep_id:
        values.pop("id", None)
    return model(**values)
