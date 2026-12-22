"""The notes behind the dashboard's constellation, one star each.

Split from `routes_insights.py` (its file-size cap); same `/insights` prefix."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from tessellate.core.deps import get_session
from tessellate.entry.manager_text import display_title
from tessellate.repo import insights as insights_repo

router = APIRouter(prefix="/insights", tags=["insights"])

#: The constellation draws this many clusters, and this many stars in one (dash-art-sky.js `CATEGORIES`, `EACH`).
SKY_CATEGORIES = 8
SKY_EACH = 24


@router.get("/sky")
def sky(session: Session = Depends(get_session)) -> list[dict]:
    """The notes the dashboard's constellation draws, one star each: the newest in each of the biggest
    categories, by name, so pointing at a star says which note it is and a press opens it."""
    return [
        {
            "id": row.id,
            "title": display_title(row.opening or ""),
            "category": row.category,
            "length": row.length or 0,
            "created_at": row.created_at.isoformat(),
        }
        for row in insights_repo.sky(session, SKY_CATEGORIES, SKY_EACH)
    ]
