"""One thing out of a backup: what it has that the notebook has not, and bringing it back (L-general-4644)."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.api import routes_board_history, routes_files
from tessellate.api.this_computer import this_computer_only
from tessellate.core import backup, deps
from tessellate.core.deps import get_session
from tessellate.entry import backup_inside, manager

#: As a restore: a phone on the network reads and changes the notebook, not its backups.
router = APIRouter(tags=["settings"], dependencies=[Depends(this_computer_only)])


@contextmanager
def _said() -> Iterator[None]:
    """A backup that is not there, or will not open, in the person's words."""
    try:
        yield
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="That backup could not be found.") from exc
    except backup_inside.FromNewer as exc:
        raise HTTPException(status_code=422, detail=backup.NEWER_BACKUP) from exc
    except backup_inside.CannotRead as exc:
        raise HTTPException(status_code=422, detail="That backup could not be read. The notebook is as it was.") from exc


@router.get("/backups/inside")
def look_inside(name: str = Query(min_length=1, max_length=120), session: Session = Depends(get_session)) -> dict:
    """What this backup has that is gone, in the bin or different now."""
    with _said():
        return backup_inside.look(session, name, deps.get_config().data_dir)


class BringBackBody(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    keys: list[str] = Field(min_length=1, max_length=backup_inside.MOST)


@router.post("/backups/bring-back")
def bring_back(body: BringBackBody, session: Session = Depends(get_session)) -> dict:
    """Those things back from the backup, and nothing else touched."""
    def unbin(token: str) -> object:
        return routes_files.restore_media(routes_files.RestoreBody(token=token), session)

    with _said():
        done = backup_inside.bring_back(session, body.name, body.keys, deps.get_config().data_dir, unbin, routes_board_history.put_canvas)
    if not done:
        raise HTTPException(status_code=409, detail="Nothing came back. Look inside that backup again to see what it has now.")
    manager.log_action(session, "restored", "data", detail=f"{len(done)} from {body.name}")
    session.commit()
    return {"back": len(done), "items": done}
