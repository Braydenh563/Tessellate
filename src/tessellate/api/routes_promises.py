"""Promises: what the person owes people and what people owe them, read out of the notes (`ai/promises.py`).

`GET /promises?state=` answers both columns in one state, a page at a time, and how many are in each, with the guesses
waiting to be marked (`ai/promises_guess.py`). `POST /promises/{id}` is the
person's word on one: done, set aside, open again, or their last word taken back. A promise that is a tick box in its
note is ticked and unticked there too, so Tasks and the note say the same.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from tessellate.ai import one_tick, promises
from tessellate.api import paging
from tessellate.core.deps import get_session

router = APIRouter(prefix="/promises", tags=["promises"])


@router.get("")
def list_promises(
    response: Response,
    state: Literal["open", "quiet", "settled", "dropped"] = "open",
    person: str = Query(default="", max_length=200),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    cursor: str | None = paging.cursor_param(),
    session: Session = Depends(get_session),
) -> dict:
    """`{mine, theirs, totals, counts, people}`: a page of each column, the one to look at first first."""
    start = paging.start(cursor, offset)
    found = promises.listing(session, state, person, limit=limit, offset=start)
    #: The two columns page together, so there is a next page while the longer one goes on.
    paging.finish(response, start, limit, max(found["totals"].values()))
    return found


class Word(BaseModel):
    state: Literal["done", "dropped", "open", "clear"]


class Outcome(BaseModel):
    state: Literal["right", "wrong", "partly", "dropped", "clear"]


@router.post("/guesses/{guess_id}")
def mark_guess(guess_id: str, body: Outcome, session: Session = Depends(get_session)) -> dict:
    """The guesses as they now stand."""
    book = promises.ledger(session)
    copies = book.guess_of(guess_id)
    if not copies:
        raise HTTPException(status_code=404, detail="That guess is no longer in your notes. Reload to see the list.")
    if body.state != "clear" and copies[0].line.due >= book.today:
        raise HTTPException(status_code=409, detail="That guess is not due yet.")
    promises.mark_guess(session, copies, body.state)
    session.commit()
    return promises.ledger(session).guesses_json()


@router.post("/{promise_id}")
def set_state(promise_id: str, body: Word, session: Session = Depends(get_session)) -> dict:
    """The promise as it now stands."""
    promise = promises.ledger(session).find(promise_id)
    if promise is None:
        raise HTTPException(status_code=404, detail="That promise is no longer in your notes. Reload to see the list.")
    was = promise.mark
    promises.set_state(session, promise, body.state)
    session.commit()
    if body.state in ("done", "open") or (body.state == "clear" and was == "done"):
        one_tick.of_promise(session, promises.ledger(session).find(promise_id) or promise, body.state == "done")
    ledger = promises.ledger(session)
    now = ledger.find(promise_id)
    if now is None:
        raise HTTPException(status_code=404, detail="That promise is no longer in your notes. Reload to see the list.")
    return ledger.as_json(now)
