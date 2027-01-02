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

from sqlalchemy.orm import Session

from tessellate.core import undo_bin
from tessellate.core.session_events import on_session

_PENDING = "files_to_drop"
_LANDED = "files_awaiting_their_row"
logger = logging.getLogger("tessellate.entries")


def after_commit(session: Session, path: Path) -> None:
    """Delete `path`, a file or a stash's folder, when this session's transaction commits; a rollback keeps it."""
    session.info.setdefault(_PENDING, []).append(Path(path))


def unless_committed(session: Session, path: Path) -> None:
    """`path` was just written for a row of this session: unless its transaction commits, delete it."""
    session.info.setdefault(_LANDED, []).append((Path(path), session.get_nested_transaction()))


def put_back(session: Session, kept: Path | None, path: Path) -> None:
    """An undone delete's file in its place again, and gone from it unless the row commits (the bin keeps
    its own until then). A file already there is left as it is."""
    if undo_bin.put_back(kept, path):
        unless_committed(session, path)


def _delete(path: Path) -> None:
    if path.is_dir():
        shutil.rmtree(path)
    else:
        path.unlink(missing_ok=True)


def _take_away(path: Path) -> None:
    try:
        _delete(path)
    except OSError as exc:
        logger.warning("couldn't take back the file of a row that did not save (%s)", type(exc).__name__)


@on_session("after_soft_rollback")
def _savepoint_undone(session: Session, previous) -> None:  # noqa: ANN001
    """A savepoint rolled back: only the files written inside it go."""
    landed = session.info.get(_LANDED, [])
    gone = [item for item in landed if item[1] is not None and item[1] is previous]
    for item in gone:
        landed.remove(item)
        _take_away(item[0])


@on_session("after_transaction_end")
def _never_committed(session: Session, transaction) -> None:  # noqa: ANN001
    """The whole ended, by a rollback, a failed commit or a plain close; `_drop` has already
    forgotten what was committed."""
    if transaction.parent is None:
        for path, _savepoint in session.info.pop(_LANDED, ()):
            _take_away(path)


@on_session("after_commit")
def _drop(session: Session) -> None:
    if session.in_nested_transaction():  # a savepoint released: the whole may still roll back
        return
    session.info.pop(_LANDED, None)
    for path in session.info.pop(_PENDING, ()):
        try:
            _delete(path)
        except OSError as exc:
            # The row is gone either way; a folder that has stopped taking
            # deletes would otherwise grow forever with nothing said.
            logger.warning("couldn't delete the file of a removed row (%s)", type(exc).__name__)


@on_session("after_rollback")
def _keep(session: Session) -> None:
    session.info.pop(_PENDING, None)
