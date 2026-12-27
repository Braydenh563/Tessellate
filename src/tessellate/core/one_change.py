"""Many acts that each commit on their own, done as one change: all of them or none.

Restore all in the Bin calls the acts the rest of the app has, and each of those commits. A failure part way (a full disk, a
locked file) left some things back and the rest not, with no Undo for the ones that were. Inside `whole` each commit only
flushes, and the one at the end is real. What waits for a commit waits for that one, and what a rollback takes back goes
with it (`core/file_drop.py`), so files and rows stay together too."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy.orm import Session


@contextmanager
def whole(session: Session) -> Iterator[None]:
    """One transaction for everything inside; an exception undoes it all and goes on up. It has the write lock from the
    start, so what the block reads to decide by is still so when it writes."""
    raw = session.connection().connection.driver_connection
    if not raw.in_transaction:
        raw.execute("BEGIN IMMEDIATE")
    session.commit = session.flush  # on this session only, and only until the block ends
    try:
        yield
    except BaseException:
        del session.commit
        session.rollback()
        raise
    del session.commit
    try:
        session.commit()
    except BaseException:
        session.rollback()
        raise
