"""One save of one note, document or file at a time (the check beside it is `api/edit_conflicts`)."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from contextlib import contextmanager

_held: dict[tuple[str, int], list] = {}
_held_guard = threading.Lock()


@contextmanager
def one_save_at_a_time(kind: str, ident: int) -> Iterator[None]:
    """Hold this note's, document's or file's save from the check to the commit.

    The check (`refuse_if_stale`) reads the text, the write replaces it, and
    nothing between kept a second save out: two PUTs with one `base_hash` both
    passed the check and the later silently overwrote the earlier (200 and 200
    in 20 of 25 rounds, L-general-119). A lock per thing, taken before the row
    is read, makes the second save see the first one's text and be refused. The
    app is one process (requests run on a thread pool), so a process lock is the
    whole of it; saves of different things never wait on each other.
    """
    key = (kind, int(ident))
    with _held_guard:
        slot = _held.setdefault(key, [threading.Lock(), 0])
        slot[1] += 1
    try:
        with slot[0]:
            yield
    finally:
        with _held_guard:
            slot[1] -= 1
            if slot[1] == 0:
                _held.pop(key, None)
