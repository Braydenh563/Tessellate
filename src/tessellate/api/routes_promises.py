"""Promises: what the person owes people and what people owe them, read out of the notes (`ai/promises.py`).

`GET /promises?state=` answers both columns in one state, a page at a time, and how many are in each, with the guesses
waiting to be marked (`ai/promises_guess.py`). `POST /promises/{id}` is the
person's word on one: done, set aside, open again, or their last word taken back. A promise that is a tick box in its
note is ticked and unticked there too, so Tasks and the note say the same. `POST /promises/guesses` marks a sentence the
reader saw no guess in.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.ai import one_tick, promises
from tessellate.api import paging, routes_note_tasks
from tessellate.core.deps import get_session
from tessellate.entry import manager_text, task_lines
from tessellate.repo import promises as promise_rows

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


class Picked(BaseModel):
    entry_id: int
    words: str = Field(min_length=1, max_length=4000)


class Before(BaseModel):
    entry_id: int
    before: str | None = None


class Seen(BaseModel):
    ids: list[str] = Field(max_length=500)


@router.post("/guesses/asked", status_code=204)
def guesses_asked(body: Seen, session: Session = Depends(get_session)) -> None:
    """The view showed these: each is asked once, so what is left unanswered is not in the list from tomorrow."""
    promises.mark_asked(session, promises.ledger(session), body.ids)
    session.commit()


@router.post("/guesses")
def guess_by_hand(body: Picked, session: Session = Depends(get_session)) -> dict:
    """The sentence of a note the picked words are in is a guess: `{id, entry_id, due, quote, state, before}`, `state`
    being "marked", "waiting" (it was one already) or "answered"."""
    try:
        here, state, before = promises.guess_by_hand(session, body.entry_id, body.words)
    except promises.NotMarked as error:
        raise HTTPException(status_code=409, detail=str(error)) from None
    session.commit()
    copies = promises.ledger(session).guess_at(*here)
    first = copies[0]
    return {
        "id": f"{first.entry_id}-{first.key}",
        "entry_id": here[0],
        "due": first.line.due.isoformat(),
        "quote": first.line.quote,
        "state": state,
        "before": before,
    }


@router.post("/guesses/{guess_id}/undo")
def unmark_by_hand(guess_id: str, body: Before, session: Session = Depends(get_session)) -> dict:
    """Take a mark by hand back: the sentence holds the word it held before. The guesses as they now stand."""
    if body.before is not None and body.before not in promise_rows.STATES:
        raise HTTPException(status_code=422, detail="That is not a word a guess can hold.")
    promises.put_back(session, promises.ledger(session).guess_of(guess_id), body.entry_id, body.before)
    session.commit()
    return promises.ledger(session).guesses_json()


@router.post("/guesses/{guess_id}")
def mark_guess(guess_id: str, body: Outcome, session: Session = Depends(get_session)) -> dict:
    """The guesses as they now stand."""
    book = promises.ledger(session)
    copies = book.guess_of(guess_id)
    if not copies:
        raise HTTPException(status_code=404, detail="That guess is no longer in your notes. Reload to see the list.")
    if body.state not in ("clear", "dropped") and copies[0].line.due >= book.today:
        raise HTTPException(status_code=409, detail="That guess is not due yet.")
    promises.mark_guess(session, copies, body.state)
    session.commit()
    return promises.ledger(session).guesses_json()


@router.post("/{promise_id}")
def set_state(
    promise_id: str,
    body: Word,
    tz_offset_minutes: int = Query(default=0, ge=-840, le=840),
    session: Session = Depends(get_session),
) -> dict:
    """The promise as it now stands, with the `reminders` its box took with it, as a task's tick answers them."""
    promise = promises.ledger(session).find(promise_id)
    if promise is None:
        raise HTTPException(status_code=404, detail="That promise is no longer in your notes. Reload to see the list.")
    was = promise.mark
    promises.set_state(session, promise, body.state)
    session.commit()
    done = body.state == "done"
    took: dict = {"reminders": []}
    if body.state in ("done", "open") or (body.state == "clear" and was == "done"):
        for said in promise.said:
            if said.line.box is not None and said.line.box != done:
                ticked = _tick(session, said, done, tz_offset_minutes)
                took["reminders"] += ticked.get("reminders", [])
                took |= {"next_due": ticked["next_due"]} if "next_due" in ticked else {}
        #: A repeating box rolled on to its next day and stands open again: the job has not ended, so nothing follows it.
        if "next_due" not in took:
            followed = one_tick.of_promise(session, promises.ledger(session).find(promise_id) or promise, done)["reminders"]
            took["reminders"] += [{"id": i, "before": {"done": not done}, "after": {"done": done}} for i in followed]
    ledger = promises.ledger(session)
    now = ledger.find(promise_id)
    if now is None:
        raise HTTPException(status_code=404, detail="That promise is no longer in your notes. Reload to see the list.")
    return ledger.as_json(now) | took


def _tick(session: Session, said: promises.Said, done: bool, tz: int) -> dict:
    """Tick the promise's own box in its note, as Tasks does. A line that has moved on since is left as it is."""
    entry = promise_rows.note(session, said.entry_id)
    if entry is None:
        return {}
    boxes = task_lines.flat(task_lines.parse(manager_text.readable_content(entry)))
    task = next((t for t in boxes if t["line"] == said.line.at), None)
    if task is None:
        return {}
    return routes_note_tasks.tick(
        said.entry_id,
        routes_note_tasks.TickIn(line=task["line"], text=task["text"], done=done),
        tz_offset_minutes=tz,
        session=session,
    )
