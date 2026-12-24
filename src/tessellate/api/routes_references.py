"""What points at a goal, a reminder or a recording (L-general-3332). A note's own list is `GET /entries/{id}/references`,
and a document, a bookmark and a contact show theirs on their page; all of them read `entry/by_address.py`."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from tessellate.core.deps import get_session
from tessellate.entry import by_address
from tessellate.repo.content import KINDS

router = APIRouter(prefix="/references", tags=["references"])


@router.get("/{kind}/{row_id}")
def references(kind: Literal["goal", "reminder", "recording"], row_id: int, session: Session = Depends(get_session)) -> dict:
    """The notes, documents, boards, maps, goals and reminders that point at it: `{items: [{kind, id, title, at}]}`."""
    adapter = KINDS[kind]
    item = adapter.find_any(session, row_id)
    if item is None or adapter.is_binned(session, item):
        raise HTTPException(status_code=404, detail=f"That {adapter.noun} could not be found.")
    return {"items": by_address.pointing_at(session, kind, item)}
