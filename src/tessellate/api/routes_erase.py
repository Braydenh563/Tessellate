"""Delete everything (L-general-991): the notebook emptied behind the password and a typed word.

Every note, document, board, reminder, file and chat goes, in every space, the
bin included; spaces other than the default are removed and the default stays,
empty. The password, the settings and the other copies in Backups stay. A copy
of the notebook is taken first, whatever the screen asked, and named in the
answer, so the notes can be brought back through Backups. The copy holds the notebook's
database, not attached files, recordings or images."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import delete as sa_delete
from sqlalchemy.orm import Session

from tessellate.api.routes_auth import MAX_PASSWORD_CHARS
from tessellate.api.routes_auth_lan import _check_password_for_lan
from tessellate.api.routes_backups import _jobs_held, _retention
from tessellate.api.routes_spaces import RESERVED_SPACE_IDS, purge_space_contents
from tessellate.api.this_computer import this_computer_only
from tessellate.core import backup, deps, jobruns
from tessellate.core.database import Base, Space
from tessellate.core.deps import get_session
from tessellate.entry import manager

router = APIRouter(tags=["backups"])
log = logging.getLogger(__name__)

#: The word that has to be typed. Compared without case or edge spaces.
ERASE_WORD = "DELETE"

#: What is made from the notes and has no space column of its own: gone with them.
#: The settings, the note types, the job history and the audit log are not content.
_DERIVED = (
    "entities", "goals", "goal_items", "goal_notes", "derived_facts", "tensions", "web_pages",
    "binned_readings", "board_libraries", "board_library_items", "board_library_marks",
    "embeddings", "embeddings_staged", "chunk_vectors", "page_reads", "entity_mentions",
)


class EraseBody(BaseModel):
    password: str | None = Field(default=None, max_length=MAX_PASSWORD_CHARS)
    word: str = Field(default="", max_length=40)


def _clear_derived(session: Session) -> None:
    """Dependents before parents, by the schema's own order."""
    tables = [t for t in reversed(Base.metadata.sorted_tables) if t.name in _DERIVED]
    for table in tables:
        session.execute(sa_delete(table))


@router.post("/notebook/erase", dependencies=[Depends(this_computer_only)])
def erase_notebook(body: EraseBody, request: Request, session: Session = Depends(get_session)) -> dict:
    """The password first (the same check and throttle as every loosening), then the word,
    then a copy, then the deletion."""
    _check_password_for_lan(request, session, body.password)
    if body.word.strip().upper() != ERASE_WORD:
        raise HTTPException(status_code=422, detail=f"Type {ERASE_WORD} to confirm.")
    if session.info.get("sealed_workspaces"):
        # A locked private space is out of every query, so it could not be emptied: say so.
        raise HTTPException(status_code=423, detail="Unlock your private spaces first, so they are deleted too. Nothing was deleted.")
    config = deps.get_config()
    try:
        with jobruns.job_run("backup", origin="you") as run:
            kept = backup.backup_now(config.db_path, config.data_dir, _retention(config), run, origin="erase")
            run.result = f"saved {kept.name}"
    except HTTPException:
        raise
    except OSError as exc:
        # No copy, no deletion: the person is told why and nothing is touched.
        raise HTTPException(
            status_code=507,
            detail=f"Couldn't save a copy first, so nothing was deleted: {exc.strerror or 'the disk refused the write'}.",
        ) from exc
    except Exception as exc:
        log.warning("erase: copy failed", exc_info=True)
        raise HTTPException(status_code=500, detail="Couldn't save a copy first, so nothing was deleted.") from exc
    to_unlink: list = []
    with _jobs_held(request):
        for space in session.query(Space).all():
            to_unlink += purge_space_contents(session, space.id)
        _clear_derived(session)
        for space in session.query(Space).filter(Space.id.notin_(RESERVED_SPACE_IDS)).all():
            session.delete(space)
        manager.log_action(session, "erased", "data", detail=f"everything deleted; copy {kept.name}")
        session.commit()
    for path in to_unlink:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            log.debug("could not remove %s", path, exc_info=True)
    return {"erased": True, "backup": kept.name}
