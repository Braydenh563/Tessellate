"""The Numbers you keep sheet (`ai/kept_numbers_store.py`): every number written down again and again, one of them
whole, the line that adds today's, and putting one away.

Nothing is stored but the keys put away: a series is read from the notes each time, so an edited, binned or newly
private note changes it at once. "Add today's" only words the line; the page saves it as an ordinary note.
"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.ai import kept_numbers, kept_numbers_store
from tessellate.ai.kept_numbers import Series
from tessellate.core import deps
from tessellate.core.config import user_now
from tessellate.core.deps import get_session

router = APIRouter(prefix="/kept-numbers", tags=["kept-numbers"])

KEY = Query(min_length=1, max_length=200)


def _today() -> date:
    return user_now(deps.get_config()).date()


def _found(session: Session, key: str) -> Series:
    kept = kept_numbers_store.one(session, key)
    if kept is None:
        raise HTTPException(status_code=404, detail="That number is no longer in your notes.")
    return kept


@router.get("")
def kept_list(session: Session = Depends(get_session)) -> dict:
    """The numbers kept, the one written most first, and the ones put away."""
    today = _today()
    every = kept_numbers_store.everything(session)
    away = {s.key for s in every if kept_numbers_store.is_away(s.key)}
    return {"numbers": [kept_numbers_store.brief(s, today) for s in every if s.key not in away],
            "hidden": [{"key": s.key, "label": s.label} for s in every if s.key in away]}


@router.get("/one")
def kept_one(key: str = KEY, session: Session = Depends(get_session)) -> dict:
    return kept_numbers_store.whole(_found(session, key), _today())


class LineIn(BaseModel):
    key: str = Field(min_length=1, max_length=200)
    typed: str = Field(min_length=1, max_length=40)


@router.post("/line")
def new_line(body: LineIn, session: Session = Depends(get_session)) -> dict:
    """The note a new reading makes, in the words the person uses ("Ran 5k 31:20"). Writes nothing."""
    kept = _found(session, body.key)
    line = kept_numbers.line_for(kept, body.typed)
    if line is None:
        raise HTTPException(status_code=422, detail=f"Type it as you usually do, like {kept.shown(kept.readings[-1])}.")
    return {"line": line}


class AwayIn(BaseModel):
    key: str = Field(min_length=1, max_length=200)
    away: bool


@router.put("/away")
def put_away(body: AwayIn) -> dict:
    kept_numbers_store.put_away(body.key, body.away)
    return {"away": body.away}
