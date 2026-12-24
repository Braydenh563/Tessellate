"""Reading a backup file: the gzip it is written in, and what the notebook in it holds."""

from __future__ import annotations

import contextlib
import gzip
import os
import shutil
import sqlite3
import tempfile
import zlib
from pathlib import Path
from urllib.parse import quote

#: A backup is written gzip-compressed (`.db.gz`, L-general-1562): a notebook's
#: pages compress several times over. Backups from before that stay plain
#: `.db`, so every reader goes through `readable`, which tells the two apart by
#: the file's first bytes and not by its name.
GZIP_MAGIC = b"\x1f\x8b"
_DAMAGED_READ = "the backup could not be read back"


def is_compressed(path: Path) -> bool:
    try:
        with open(path, "rb") as handle:
            return handle.read(2) == GZIP_MAGIC
    except OSError:
        return False


@contextlib.contextmanager
def readable(path: Path):
    """A plain SQLite file for `path`: itself when it is one, else a temp
    decompression of it, removed on exit. A truncated or damaged gzip is an
    `OSError`, the same as a plain copy that cannot be read."""
    if not is_compressed(path):
        yield path
        return
    handle, name = tempfile.mkstemp(suffix=".db", prefix="tessellate_backup_read_")
    plain = Path(name)
    try:
        try:
            with os.fdopen(handle, "wb") as out, gzip.open(path, "rb") as source:
                shutil.copyfileobj(source, out, 1 << 20)
        except (OSError, EOFError, zlib.error) as exc:
            raise OSError(0, _DAMAGED_READ) from exc
        yield plain
    finally:
        plain.unlink(missing_ok=True)


def compress_file(source: Path, destination: Path) -> None:
    """gzip `source` into `destination`, a copy that is whole or absent."""
    with open(source, "rb") as plain, gzip.open(destination, "wb", compresslevel=6) as out:
        shutil.copyfileobj(plain, out, 1 << 20)


def notebook_counts(path: Path) -> dict | None:
    """The notes and documents a notebook file holds, as the library counts
    them (not binned, archived, drafts or boards), read-only, so a restore
    confirm can say what it brings back (audit 1028 S69). None when the file
    cannot be read: the confirm then says nothing rather than failing."""
    try:
        with readable(path) as plain:
            return _counts(plain)
    except OSError:
        return None


def open_file(path: Path, mode: str = "ro", **options) -> sqlite3.Connection:
    """A notebook file that has to be there: with a plain path SQLite makes a missing one. Its name is quoted, because
    in the address form a `?` or `#` in a folder's name ends the path and another, empty file is opened."""
    return sqlite3.connect(f"file:{quote(str(path), safe='/:' + os.sep)}?mode={mode}", uri=True, **options)


def _counts(path: Path) -> dict | None:
    try:
        connection = open_file(path)
    except sqlite3.Error:
        return None
    try:
        notes = connection.execute(
            "SELECT COUNT(*) FROM entries WHERE is_deleted = 0 AND archived_at IS NULL"
            " AND is_draft = 0 AND is_board = 0"
        ).fetchone()[0]
        documents = connection.execute(
            "SELECT COUNT(*) FROM documents WHERE archived_at IS NULL AND deleted_at IS NULL"
        ).fetchone()[0]
    except sqlite3.Error:
        return None
    finally:
        connection.close()
    return {"notes": notes, "documents": documents}
