"""Many acts that each commit on their own, done as one change: all of them or none.

Restore all in the Bin calls the acts the rest of the app has, and each of those commits. A failure part way (a full disk, a
locked file) left some things back and the rest not, with no Undo for the ones that were. Inside `whole` each commit only
flushes, and the one at the end is real. What waits for a commit waits for that one, and what a rollback takes back goes
with it (`core/file_drop.py`), so files and rows stay together too."""

from __future__ import annotations

import time
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy.orm import Session


#: Notes moved in one change: about 7 s of the notebook's one writer, inside the 15 s a save beside it waits.
AT_ONCE = 3000
#: What anything that is not a note costs beside one (measured 2027-01-02: 1.5 ms a note, 5 to 9 ms a reminder).
WEIGHT = 5
#: SQLite wakes a save that waits for the writer every 0.1 s: a shorter gap between two lots can pass it by.
GAP_SECONDS = 0.12


def lots(work: dict[str, list]) -> list[dict[str, list]]:
    """`work`, `{kind: [things]}`, cut in its own order into what one change may hold; always one at least,
    and the first is empty only when there is nothing to do: a caller that takes lots until there are none left must get on."""
    out: list[dict[str, list]] = [{}]
    whole_lot = room = max(AT_ONCE, WEIGHT)
    for kind, things in work.items():
        weight = 1 if kind in ("note", "notes") else WEIGHT
        at = 0
        while at < len(things):
            some = things[at : at + room // weight]
            if some:
                out[-1][kind] = some
                at, room = at + len(some), room - len(some) * weight
            if at < len(things):
                out.append({})
                room = whole_lot
    return out


def let_others_write() -> None:
    """Between two lots: a save that waits beside them has its turn."""
    time.sleep(GAP_SECONDS)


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
