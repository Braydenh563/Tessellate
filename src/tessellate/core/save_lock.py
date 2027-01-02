"""One save of one note, document or file at a time (the check beside it is `api/edit_conflicts`)."""

from __future__ import annotations

import logging
import os
import sys
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

logger = logging.getLogger(__name__)

_held: dict[tuple[str, int], list] = {}
_held_guard = threading.Lock()

#: Where the notebook is; deps.py sets it.
data_dir_source: Callable[[], str | os.PathLike[str]] | None = None
FILE = "saves.lock"
KINDS = ("entry", "document", "file")
#: A save takes milliseconds. Past this the other copy is stuck, and the person's own save goes on.
WAIT_SECONDS = 10.0
#: POSIX drops all of a process's locks on a file when any handle to it closes, so there is one, kept.
_shared: tuple[Path, int] | None = None
_shared_guard = threading.Lock()


def _open_shared(path: Path) -> int:
    global _shared
    with _shared_guard:
        if _shared and _shared[0] == path and os.fstat(_shared[1]).st_nlink:
            return _shared[1]
        if _shared:
            os.close(_shared[1])
            _shared = None
        _shared = (path, os.open(path, os.O_RDWR | os.O_CREAT, 0o600))
        return _shared[1]


def _try_byte(handle: int, place: int, take: bool) -> None:
    """Take or let go one byte of the file; `OSError` while another process has it."""
    if sys.platform == "win32":
        import msvcrt

        os.lseek(handle, place, os.SEEK_SET)
        msvcrt.locking(handle, msvcrt.LK_NBLCK if take else msvcrt.LK_UNLCK, 1)
        return
    import fcntl

    fcntl.lockf(handle, (fcntl.LOCK_EX | fcntl.LOCK_NB) if take else fcntl.LOCK_UN, 1, place)


@contextmanager
def _alone_among_copies(key: tuple[str, int]) -> Iterator[None]:
    """Hold this thing against another copy of the app on the same folder. The system lets go if this one dies.

    A folder that takes no lock (read-only, some network drives) is served as before: one copy's saves still wait
    for each other."""
    handle, own = None, sys.platform == "win32"
    place = key[1] * len(KINDS) + KINDS.index(key[0])
    try:
        if data_dir_source is not None:
            path = Path(data_dir_source()) / FILE
            handle = os.open(path, os.O_RDWR | os.O_CREAT) if own else _open_shared(path)
    except OSError as exc:
        logger.debug("no lock file for saves: %s", exc)
    taken, end = False, time.monotonic() + WAIT_SECONDS
    while handle is not None and not taken and time.monotonic() < end:
        try:
            _try_byte(handle, place, True)
            taken = True
        except (BlockingIOError, PermissionError):
            time.sleep(0.01)
        except OSError as exc:
            logger.debug("this folder takes no locks: %s", exc)
            break
    try:
        yield
    finally:
        try:
            if taken:
                _try_byte(handle, place, False)
            if own and handle is not None:
                os.close(handle)
        except OSError as exc:
            logger.debug("a save's lock was gone before it: %s", exc)


@contextmanager
def one_save_at_a_time(kind: str, ident: int) -> Iterator[None]:
    """Hold this note's, document's or file's save from the check to the commit.

    The check (`refuse_if_stale`) reads the text, the write replaces it, and
    nothing between kept a second save out: two PUTs with one `base_hash` both
    passed the check and the later silently overwrote the earlier (200 and 200
    in 20 of 25 rounds, L-general-119). A lock per thing, taken before the row
    is read, makes the second save see the first one's text and be refused.
    Requests run on a thread pool, so that is a thread lock; a second copy of
    the app on the folder (a container beside the desktop app, a server started
    by hand) is kept out by a lock on a byte of `saves.lock` (without it
    both of two such saves were taken in 25 of 25 rounds, scripts/bad_days.py). Saves of different things never wait on each other.
    """
    key = (kind, int(ident))
    with _held_guard:
        slot = _held.setdefault(key, [threading.Lock(), 0])
        slot[1] += 1
    try:
        with slot[0], _alone_among_copies(key):
            yield
    finally:
        with _held_guard:
            slot[1] -= 1
            if slot[1] == 0:
                _held.pop(key, None)
