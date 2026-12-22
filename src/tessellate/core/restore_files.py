"""The files of a full backup, put back whole or not at all (L-general-3307).

A full backup is a notebook and its files. They used to be written over the
live ones one by one after the notebook was swapped, so a damaged byte in one,
a full disk or a kill left a new notebook with old, cut or missing files. Now
every file is unpacked and checked in a folder of its own first (`unpack`), the
notebook is swapped, and the files are renamed into place (`put`), which cannot
run out of space. A kill between the two is finished at the next start
(`resume`): a mark names the notebook file about to be swapped in by its inode,
which a rename keeps, so the start knows whether the swap happened.
"""

from __future__ import annotations

import contextlib
import errno
import json
import logging
import os
import shutil
import zipfile
import zlib
from collections.abc import Callable
from pathlib import Path

from tessellate.core.atomic_io import atomic_write_json

logger = logging.getLogger(__name__)

_MARK = "swap.json"
_FILES = "files"


def staging(data_dir: Path) -> Path:
    return Path(data_dir) / ".restore-files"


def unpack(
    archive: zipfile.ZipFile, data_dir: Path, targets: Callable[[str], Path | None], skip: tuple[str, ...], chunk: int
) -> tuple[int, int]:
    """Unpack every file into the staging folder: (files, refused). Reading a
    member to its end checks it, so a damaged one raises one of `zipread.UNREADABLE` here,
    before anything live is touched."""
    shutil.rmtree(staging(data_dir), ignore_errors=True)
    root = (staging(data_dir) / _FILES).resolve()
    ready = refused = 0
    for info in archive.infolist():
        if info.is_dir() or info.filename in skip:
            continue
        target = targets(info.filename)
        if target is None:
            refused += 1
            continue
        staged = root / target.relative_to(Path(data_dir).resolve())
        staged.parent.mkdir(parents=True, exist_ok=True)
        with archive.open(info) as source, open(staged, "wb") as sink:
            shutil.copyfileobj(source, sink, chunk)
        ready += 1
    return ready, refused


def mark(data_dir: Path, incoming: Path) -> None:
    """Called with the checked notebook file just before it is renamed over the live one."""
    if staging(data_dir).is_dir():
        atomic_write_json(staging(data_dir) / _MARK, {"inode": incoming.stat().st_ino})


def _put(staged: Path, target: Path) -> None:
    """A folder on another drive (a mounted `uploads/`) takes no rename from this one, so the file is copied
    beside its target first: the live one is whole until the last step. One name for each target, so a copy a
    kill cut is written over when the next start finishes the restore."""
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.replace(staged, target)
        return
    except OSError as exc:
        if exc.errno != errno.EXDEV:
            raise
    beside = target.with_name(f".restore-{zlib.crc32(target.name.encode()):08x}.tmp")
    try:
        shutil.copyfile(staged, beside)
        os.replace(beside, target)
    finally:
        beside.unlink(missing_ok=True)
    staged.unlink(missing_ok=True)


def swapped(data_dir: Path, db_path: Path) -> bool:
    """Whether the live notebook is the one `mark` named: the rename happened."""
    try:
        return json.loads((staging(data_dir) / _MARK).read_text(encoding="utf-8"))["inode"] == db_path.stat().st_ino
    except (OSError, ValueError, KeyError, TypeError):
        return False


def put(data_dir: Path) -> int:
    """Rename every staged file into place, then drop the folder: how many are
    still to come. One the system refuses (Windows, a file another program holds
    open) is left staged with the mark, and the next start tries it again: the
    notebook is already the restored one, so stopping here would leave a mix."""
    root = staging(data_dir) / _FILES
    left = 0
    for staged in [p for p in root.rglob("*") if p.is_file()]:
        try:
            _put(staged, Path(data_dir) / staged.relative_to(root))
        except OSError:
            left += 1
            logger.warning("a restored file could not be put in place yet", exc_info=True)
    if not left:
        discard(data_dir)
    return left


def discard(data_dir: Path) -> None:
    #: The mark first: a folder half removed must never read as one to finish.
    with contextlib.suppress(OSError):
        (staging(data_dir) / _MARK).unlink(missing_ok=True)
        shutil.rmtree(staging(data_dir), ignore_errors=True)


def resume(data_dir: Path, db_path: Path) -> bool:
    """At the start: finish a restore a kill cut after its swap, drop one cut
    before it, and remove the notebook copies either left. True when one was finished."""
    for name in (".restore-tmp", ".import-tmp"):
        for side in ("", "-wal", "-shm", "-journal"):
            with contextlib.suppress(OSError):
                db_path.with_name(f"{db_path.name}{name}{side}").unlink(missing_ok=True)
    if not staging(data_dir).is_dir():
        return False
    if not swapped(data_dir, db_path):
        discard(data_dir)
        return False
    left = put(data_dir)
    logger.warning("a restore the last run did not finish: %s", f"{left} files are still held by another program" if left else "finished")
    return not left
