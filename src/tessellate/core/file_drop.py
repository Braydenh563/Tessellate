"""A row and its file change together: a deleted row's file goes once the delete is on disk, not
before, and a new row's file goes again when the row does not land.

A route that unlinked a file and then failed to commit (a locked database, a
full disk) answered "try again" with the row still listed and its bytes gone
(audit w-security-1222). A row that is gone and a file that is still there is a
leftover the clean-up finds; the other way round is a lost file.

A new file whose row failed to save was a leftover nothing finds: the clean-up counts rows
(L-general-3829). `unless_committed` takes it away again.
"""

from __future__ import annotations

import logging
import shutil
from pathlib import Path

from sqlalchemy import event
from sqlalchemy.orm import Session

_PENDING = "files_to_drop"
_LANDED = "files_awaiting_their_row"
logger = logging.getLogger("tessellate.entries")


def after_commit(session: Session, path: Path) -> None:
    """Delete `path` when this session's transaction commits; a rollback keeps it."""
    session.info.setdefault(_PENDING, []).append(Path(path))


def unless_committed(session: Session, path: Path, back_to: Path | None = None) -> None:
    """`path` was just written for a row of this session: unless its transaction commits, delete it,
    or move it to `back_to` when it came from there (an undo that failed keeps what it can undo)."""
    session.info.setdefault(_LANDED, []).append((Path(path), back_to, session.get_nested_transaction()))


def put_back(session: Session, kept: Path, path: Path) -> None:
    """Move an undone delete's file from the bin to its place, and back again unless the row commits."""
    shutil.move(str(kept), str(path))
    unless_committed(session, path, back_to=kept)


def _take_away(path: Path, back_to: Path | None) -> None:
    try:
        if back_to is None:
            path.unlink(missing_ok=True)
        elif path.exists() and not back_to.exists():
            shutil.move(str(path), str(back_to))
    except OSError as exc:
        logger.warning("couldn't take back the file of a row that did not save (%s)", type(exc).__name__)


@event.listens_for(Session, "after_soft_rollback")
def _savepoint_undone(session: Session, previous) -> None:  # noqa: ANN001
    """A savepoint rolled back: only the files written inside it go."""
    landed = session.info.get(_LANDED, [])
    gone = [item for item in landed if item[2] is not None and item[2] is previous]
    for item in gone:
        landed.remove(item)
        _take_away(item[0], item[1])


@event.listens_for(Session, "after_transaction_end")
def _never_committed(session: Session, transaction) -> None:  # noqa: ANN001
    """The whole ended, by a rollback, a failed commit or a plain close; `_drop` has already
    forgotten what was committed."""
    if transaction.parent is None:
        for path, back_to, _savepoint in session.info.pop(_LANDED, ()):
            _take_away(path, back_to)


@event.listens_for(Session, "after_commit")
def _drop(session: Session) -> None:
    if session.in_nested_transaction():  # a savepoint released: the whole may still roll back
        return
    session.info.pop(_LANDED, None)
    for path in session.info.pop(_PENDING, ()):
        try:
            path.unlink(missing_ok=True)
        except OSError as exc:
            # The row is gone either way; a folder that has stopped taking
            # deletes would otherwise grow forever with nothing said.
            logger.warning("couldn't delete the file of a removed row (%s)", type(exc).__name__)


@event.listens_for(Session, "after_rollback")
def _keep(session: Session) -> None:
    session.info.pop(_PENDING, None)
