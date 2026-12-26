"""The night shift, on demand (WORLD_CLASS_PLAN 15, I1).

One route: run a pass now, inside a budget. The scheduled half lives in
`ai/autonomous.py`, which already owns the interval, the battery guard, the
cancel and snooze protocol and the `system:librarian` attribution, and a
second scheduler beside it would be a second answer to every one of those
questions.

Separate from `routes_learned.py` on purpose even though the two are halves
of one feature: `/learned` is what the person reads and corrects, `/night` is
what the app does, and the day either grows a review list or a second runner
they part company entirely.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response

from tessellate.api import paging
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.ai import facts, night_run
from tessellate.core.deps import get_session

router = APIRouter(prefix="/night", tags=["night"])


class RunBody(BaseModel):
    #: Tokens. A real limit rather than decoration: the pass stops inside it
    #: and says in `stopped_reason` that it did, so a notebook too big for one
    #: night is resumed rather than half-read and silently declared done.
    #: Left out, it is the scheduled pass's own budget (the
    #: `night_shift_budget_tokens` preference, 20,000 unset): Run now in
    #: Background jobs and the Dashboard's "Read my notes now" sent nothing and
    #: got 2,000, so with a model running they stopped after a few notes and
    #: read as broken beside the scheduled pass (reported 2026-10-06).
    budget: int | None = Field(default=None, ge=1, le=1_000_000)
    #: Read every note again rather than only what changed. Never re-derives
    #: an edited or deleted fact: `force` moves the cursor, it does not
    #: override the lifecycle.
    force: bool = False


@router.post("/run")
def run_now(body: RunBody, session: Session = Depends(get_session)) -> dict:
    """One pass, now.

    Returns `{"paused": true}` rather than an error when the switch is off:
    the caller asked a reasonable question and the honest answer is that this
    runner is switched off, which is a state the person chose and the UI has
    to be able to show.
    """
    return night_run.run_now(session, budget=body.budget, force=body.force)


@router.get("/latest")
def latest(session: Session = Depends(get_session)) -> dict:
    """The morning card: the latest pass, what it found that is still
    visible, a few of each kind, and the last pass that found anything when
    the latest found nothing. `{"run": null}` before the first pass."""
    return facts.latest_card(session)


@router.get("/runs/{run_id}/facts")
def run_facts(
    response: Response,
    run_id: int,
    kind: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    cursor: str | None = paging.cursor_param(),
    session: Session = Depends(get_session),
) -> dict:
    """The review list behind one line of the card, paged."""
    offset = paging.start(cursor, offset)
    from tessellate.repo import night as night_repo

    if not night_repo.run_exists(session, run_id):
        raise HTTPException(status_code=404, detail="That night run could not be found.")
    rows, total = facts.run_facts(session, run_id, kind=kind, limit=limit, offset=offset)
    paging.finish(response, offset, limit, total)
    return {"items": [facts.as_json(row) for row in rows], "total": total}
