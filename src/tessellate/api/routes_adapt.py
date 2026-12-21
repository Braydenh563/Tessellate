"""Settings, Adapt to me: one route over `ai/adapt.py`'s registry (L-world-class-2074)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.ai import adapt
from tessellate.core.deps import get_session

router = APIRouter(prefix="/adapt", tags=["adapt"])


class TextBody(BaseModel):
    text: str = Field(max_length=500)


class SwitchBody(BaseModel):
    on: bool


def _run(session: Session, call):  # noqa: ANN001, ANN202
    try:
        result = call()
    except adapt.Unknown as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except adapt.Unsupported as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    session.commit()
    return result


@router.get("")
def overview(session: Session = Depends(get_session)) -> dict:
    return adapt.overview(session)


@router.put("/switch")
def switch(body: SwitchBody) -> dict:
    return {"on": adapt.set_on(body.on)}


@router.patch("/{source}/{item}")
def edit_item(source: str, item: str, body: TextBody, session: Session = Depends(get_session)) -> dict:
    _run(session, lambda: adapt.edit(session, source, item, body.text))
    return {"status": "ok"}


@router.delete("/{source}/{item}")
def remove_item(source: str, item: str, session: Session = Depends(get_session)) -> dict:
    _run(session, lambda: adapt.remove(session, source, item))
    return {"status": "ok"}


@router.post("/{source}/reset")
def reset_source(source: str, session: Session = Depends(get_session)) -> dict:
    return {"changed": _run(session, lambda: adapt.reset(session, source))}
