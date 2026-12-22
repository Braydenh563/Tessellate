"""Promises: what the person owes people and what people owe them, read out of the notes (`ai/promises.py`).

`GET /promises?state=` answers both columns in one state and how many are in each. `POST /promises/{id}` is the
person's word on one: done, set aside, open again, or their last word taken back. A promise that is a tick box in its
note is ticked and unticked there too, so Tasks and the note say the same.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from tessellate.ai import promises
from tessellate.api import routes_note_tasks
from tessellate.core.database import Entry
from tessellate.core.deps import get_session
from tessellate.entry import manager_text, task_lines

router = APIRouter(prefix="/promises", tags=["promises"])


@router.get("")
def list_promises(
    state: Literal["open", "quiet", "settled", "dropped"] = "open", session: Session = Depends(get_session)
) -> dict:
    """`{mine, theirs, counts}`, the one to look at first first in each."""
    return promises.listing(session, state)


class Word(BaseModel):
    state: Literal["done", "dropped", "open", "clear"]


@router.post("/{promise_id}")
def set_state(promise_id: str, body: Word, session: Session = Depends(get_session)) -> dict:
    """The promise as it now stands."""
    promise = promises.Ledger(session).find(promise_id)
    if promise is None:
        raise HTTPException(status_code=404, detail="That promise is no longer in your notes. Reload to see the list.")
    promises.set_state(session, promise, body.state)
    session.commit()
    if body.state in ("done", "open"):
        for said in promise.said:
            if said.line.box is not None and said.line.box != (body.state == "done"):
                _tick(session, said, body.state == "done")
    ledger = promises.Ledger(session)
    now = ledger.find(promise_id)
    if now is None:
        raise HTTPException(status_code=404, detail="That promise is no longer in your notes. Reload to see the list.")
    return ledger.as_json(now)


def _tick(session: Session, said: promises.Said, done: bool) -> None:
    """Tick the promise's own box in its note, as Tasks does. A line that has moved on since is left as it is."""
    entry = session.get(Entry, said.entry_id)
    if entry is None:
        return
    boxes = task_lines.flat(task_lines.parse(manager_text.readable_content(entry)))
    task = next((t for t in boxes if t["line"] == said.line.at), None)
    if task is None:
        return
    routes_note_tasks.tick(
        said.entry_id, routes_note_tasks.TickIn(line=task["line"], text=task["text"], done=done), session
    )
