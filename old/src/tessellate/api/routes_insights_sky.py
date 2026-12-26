"""The notes behind the dashboard's constellation, one star each.

Split from `routes_insights.py` (its file-size cap); same `/insights` prefix."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from tessellate.core.deps import get_session
from tessellate.entry.manager_text import display_title
from tessellate.repo import insights as insights_repo

router = APIRouter(prefix="/insights", tags=["insights"])

#: The constellation draws this many clusters, and this many stars in one (dash-art-sky.js `CATEGORIES`, `EACH`).
SKY_CATEGORIES = 8
SKY_EACH = 24
#: The larger view has room for more of both (dash-art-view.js asks for this many).
SKY_CATEGORIES_MOST = 24
SKY_EACH_MOST = 96


@router.get("/sky")
def sky(
    session: Session = Depends(get_session),
    each: Annotated[int, Query(ge=1, le=SKY_EACH_MOST)] = SKY_EACH,
    categories: Annotated[int, Query(ge=1, le=SKY_CATEGORIES_MOST)] = SKY_CATEGORIES,
) -> list[dict]:
    """The notes the dashboard's constellation draws, one star each: the newest in each of the biggest
    categories, by name, so pointing at a star says which note it is and a press opens it. `links` are the
    other stars it is linked to: the sky's lines. A link to a note that is no star (a private one) is left out."""
    rows = insights_repo.sky(session, categories, each)
    linked = insights_repo.sky_links(session, [row.id for row in rows])
    return [
        {
            "id": row.id,
            "title": display_title(row.opening or ""),
            "category": row.category,
            "length": row.length or 0,
            "created_at": row.created_at.isoformat(),
            "links": linked.get(row.id, []),
        }
        for row in rows
    ]


@router.get("/sky/made")
def sky_made(session: Session = Depends(get_session)) -> dict[str, list[list[int]]]:
    """How many notes each category had at any time, for the sky on a past day (`insights_repo.sky_made`)."""
    return insights_repo.sky_made(session)


@router.get("/sky/between")
def sky_between(session: Session = Depends(get_session)) -> list[tuple[str, str, int]]:
    """How many links each two categories share: the more, the nearer they stand (`insights_repo.sky_between`)."""
    return insights_repo.sky_between(session)
