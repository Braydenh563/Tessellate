"""Merge two confirmed cards on the same notes, and undo it (L-ui-modernisation-311).
Split from `routes_insights.py` (its file-size cap); same `/insights` prefix."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from tessellate.api.routes_insights import _confirmed_or_404
from tessellate.core.deps import get_session

router = APIRouter(prefix="/insights", tags=["insights"])


class ConfirmedMerge(BaseModel):
    """The card folded into the one in the path."""

    from_id: int


@router.post("/confirmed/{fact_id}/merge")
def merge_confirmed(fact_id: int, body: ConfirmedMerge, session: Session = Depends(get_session)) -> dict:
    """Merge: a card on the same notes (Gym under Exercise) is folded into this one; its tag still reaches it."""
    from tessellate.ai import insights_twins

    keep = _confirmed_or_404(session, fact_id)
    gone = _confirmed_or_404(session, body.from_id)
    try:
        insights_twins.merge_confirmed(session, keep, gone)
    except ValueError as exc:  # the one refusal merge_confirmed raises
        raise HTTPException(status_code=422, detail="Those two do not rest on the same notes.") from exc
    session.commit()
    return {"id": fact_id, "merged_id": body.from_id}


@router.post("/confirmed/{fact_id}/unmerge")
def unmerge_confirmed(fact_id: int, body: ConfirmedMerge, session: Session = Depends(get_session)) -> dict:
    """Undo of Merge: the folded card is back on its own."""
    from tessellate.ai import insights, insights_twins

    keep = _confirmed_or_404(session, fact_id)
    gone = insights.removed_confirmed(session, body.from_id)
    if gone is None:
        raise HTTPException(status_code=404, detail="That confirmed pattern is not merged.")
    insights_twins.unmerge_confirmed(session, keep, gone)
    session.commit()
    return {"id": fact_id, "restored_id": body.from_id}
