"""Reads are counted off the request (L-general-676).

A chat question counts every note it surfaced as "used" (`access_count`). That
was an UPDATE inside the request's own transaction: under 45 slow turns the
write queued behind SQLite's single writer for up to 1.7 s while its request
thread was held. Now the request only notes the ids here, and one listed
background thread (`jobs.thread`) writes them in a single batched UPDATE:
bumps that arrive while it runs are folded into its next pass, so a burst is
one write, not one per turn. Nothing is lost at quit that matters: a count of
reads is not the notebook.

`settle()` waits for the writer; tests and anything that must read the number
straight after use it."""

from __future__ import annotations

import logging
import threading
from collections import Counter

from sqlalchemy import update

logger = logging.getLogger("tessellate.read_counts")

_lock = threading.Lock()
_pending: Counter[int] = Counter()
_running: threading.Thread | None = None


def bump(ids: list[int]) -> None:
    """Note one read on each note; the write happens on the background thread."""
    global _running  # noqa: PLW0603
    if not ids:
        return
    from tessellate.core import jobs

    with _lock:
        _pending.update(ids)
        if _running is not None:
            return
        _running = jobs.thread("read-counts", _drain)


def _take() -> Counter[int]:
    global _running  # noqa: PLW0603
    with _lock:
        batch = Counter(_pending)
        _pending.clear()
        if not batch:
            _running = None
        return batch


def _drain() -> None:
    from tessellate.core import deps
    from tessellate.core.database import UNCOUNTED, Entry

    while batch := _take():
        try:
            with deps.get_db().session() as session:
                for amount in sorted(set(batch.values())):
                    ids = [i for i, n in batch.items() if n == amount]
                    #: Names `updated_at` so its `onupdate` does not move the note's edit time: reading is not editing.
                    session.execute(
                        update(Entry)
                        .where(Entry.id.in_(ids))
                        .values(access_count=Entry.access_count + amount, updated_at=Entry.updated_at)
                        .execution_options(synchronize_session=False, **{UNCOUNTED: True})
                    )
                session.commit()
        except Exception as exc:  # noqa: BLE001  # top of a worker thread; a lost count is not worth a crash
            logger.warning("read counts not written: %s", exc)


def settle(timeout: float = 5.0) -> None:
    """Wait until every noted read has been written."""
    worker = _running
    if worker is not None:
        worker.join(timeout)
