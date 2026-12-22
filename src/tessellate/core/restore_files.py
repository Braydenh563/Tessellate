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

#: What reading a damaged member raises: a wrong checksum, bytes that are not
#: the compressed stream, or a stream that stops early.
DAMAGED = (zipfile.BadZipFile, zlib.error, EOFError)


def staging(data_dir: Path) -> Path:
    return Path(data_dir) / ".restore-files"


def unpack(
    archive: zipfile.ZipFile, data_dir: Path, targets: Callable[[str], Path | None], skip: tuple[str, ...], chunk: int
) -> tuple[int, int]:
    """Unpack every file into the staging folder: (files, refused). Reading a
    member to its end checks it, so a damaged one raises one of `DAMAGED` here,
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
    target.parent.mkdir(parents=True, exist_ok=True)
    os.replace(staged, target)


def put(data_dir: Path) -> int:
    """Rename every staged file into place, then drop the folder. Safe to run again."""
    root = staging(data_dir) / _FILES
    done = 0
    for staged in [p for p in root.rglob("*") if p.is_file()]:
        _put(staged, Path(data_dir) / staged.relative_to(root))
        done += 1
    discard(data_dir)
    return done


def discard(data_dir: Path) -> None:
    #: The mark first: a folder half removed must never read as one to finish.
    (staging(data_dir) / _MARK).unlink(missing_ok=True)
    shutil.rmtree(staging(data_dir), ignore_errors=True)


def resume(data_dir: Path, db_path: Path) -> int:
    """At the start: finish a restore a kill cut after its swap, drop one cut
    before it, and remove the notebook copies either left. The files put back."""
    for name in (".restore-tmp", ".import-tmp"):
        for side in ("", "-wal", "-shm", "-journal"):
            db_path.with_name(f"{db_path.name}{name}{side}").unlink(missing_ok=True)
    if not staging(data_dir).is_dir():
        return 0
    try:
        inode = json.loads((staging(data_dir) / _MARK).read_text(encoding="utf-8"))["inode"]
        swapped = db_path.stat().st_ino == inode
    except (OSError, ValueError, KeyError, TypeError):
        swapped = False
    if not swapped:
        discard(data_dir)
        return 0
    done = put(data_dir)
    logger.warning("a restore the last run did not finish was finished: %d files put back", done)
    return done
