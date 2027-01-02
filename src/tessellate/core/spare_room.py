"""Room kept aside in the notebook's own folder, for the day the disk fills.

A database cannot delete anything without writing first, so on a disk with nothing left the notebook could not save a
note, empty its bin or even open again (measured on a full tmpfs, 2026-12-27). A file of `SIZE` bytes is kept while the
disk has plenty. The first change that finds no room deletes it, and the space it held is what notes are saved in until
the person has cleared some: pictures, files and backups are refused meanwhile (`api/app_guards.SpaceGuard`,
`check_backup`), and the last of it answers only what makes room. It is made again once there is plenty.
"""

from __future__ import annotations

import errno
import logging
import os
import threading
from pathlib import Path

from tessellate.core import diskspace

logger = logging.getLogger("tessellate.diskspace")

NAME = "kept-for-a-full-disk.bin"
SIZE = 24 * 1024 * 1024
#: The file says what it is to anybody who opens the folder.
_ABOUT = (
    b"Tessellate keeps this file so that your notes still save when the disk is full.\n"
    b"It is safe to delete, and is made again when there is room.\n"
)

_lock = threading.Lock()
_low: set[str] = set()
#: The folders this run sets room aside in: `hold` was asked once, at the start.
_kept_for: set[str] = set()


def path(data_dir: str | os.PathLike[str]) -> Path:
    return Path(data_dir) / NAME


def forget() -> None:
    _low.clear()
    _kept_for.clear()


def hold(data_dir: str | os.PathLike[str]) -> bool:
    """Set the room aside, when the disk has it to spare. True when it is held."""
    target = path(data_dir)
    with _lock:
        _kept_for.add(str(data_dir))
        if not (target.is_file() and target.stat().st_size >= SIZE):
            free = diskspace.free_bytes(data_dir)
            if free is None or free < SIZE + diskspace.LOW_SPACE_BYTES:
                if free is not None and free < SIZE:  # living on it already, since before this start
                    _low.add(str(data_dir))
                return False
            try:
                with diskspace.partial_write(target), target.open("wb") as out:
                    #: Random, so that no file system can keep it in less room than it says.
                    out.write(_ABOUT)
                    out.write(os.urandom(SIZE - len(_ABOUT)))
            except OSError:
                logger.debug("no room set aside", exc_info=True)
                return False
        _low.discard(str(data_dir))
        return True


def give(data_dir: str | os.PathLike[str]) -> bool:
    """The disk is full: hand the room back. True when there was any."""
    with _lock:
        try:
            path(data_dir).unlink()
        except OSError:
            return False
        _low.add(str(data_dir))
    logger.warning("the disk is full: the room kept aside is being used, so notes still save")
    return True


def low(data_dir: str | os.PathLike[str]) -> bool:
    return str(data_dir) in _low


def owed(data_dir: str | os.PathLike[str]) -> bool:
    """No room is set aside here now: it was used, the start had none, or somebody deleted the file."""
    return low(data_dir) or (str(data_dir) in _kept_for and not path(data_dir).is_file())


def left(data_dir: str | os.PathLike[str]) -> int | None:
    """Bytes left while the notebook lives on the room it kept, or None on a disk with room. Asked before each
    change: gives the room up when the disk has just filled, and sets it aside again when there is plenty."""
    free = diskspace.free_bytes(data_dir)
    if free is None:
        return None
    if free < diskspace.WRITE_HEADROOM_BYTES and give(data_dir):
        return diskspace.free_bytes(data_dir)
    if free >= SIZE + diskspace.LOW_SPACE_BYTES and owed(data_dir) and hold(data_dir):
        return None
    if not low(data_dir):
        return None
    return free


def check_backup(data_dir: str | os.PathLike[str], wanted: int) -> None:
    """Refuse a backup that would eat the room notes are being saved in."""
    room = left(data_dir)
    if room is not None and room < wanted + SIZE:
        raise OSError(errno.ENOSPC, "No space left on device")
