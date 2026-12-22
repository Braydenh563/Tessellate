"""A deleted row's file goes once the delete is on disk, not before.

A route that unlinked a file and then failed to commit (a locked database, a
full disk) answered "try again" with the row still listed and its bytes gone
(audit w-security-1222). A row that is gone and a file that is still there is a
leftover the clean-up finds; the other way round is a lost file.
"""

from __future__ import annotations

import logging
from pathlib import Path

from sqlalchemy import event
from sqlalchemy.orm import Session

_PENDING = "files_to_drop"
logger = logging.getLogger("tessellate.entries")


def after_commit(session: Session, path: Path) -> None:
    """Delete `path` when this session's transaction commits; a rollback keeps it."""
    session.info.setdefault(_PENDING, []).append(Path(path))


@event.listens_for(Session, "after_commit")
def _drop(session: Session) -> None:
    if session.in_nested_transaction():  # a savepoint released: the whole may still roll back
        return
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
