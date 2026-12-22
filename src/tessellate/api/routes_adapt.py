"""Settings, Adapt to me: one route over `ai/adapt.py`'s registry (L-world-class-2074)."""

from __future__ import annotations

import importlib
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.ai import adapt, adapt_home
from tessellate.core.deps import get_config, get_session

# The route owns loading the built-in sources: `adapt` imports none, so the registry closes no import cycle.
importlib.import_module("tessellate.ai.adapt_sources")

router = APIRouter(prefix="/adapt", tags=["adapt"])


class TextBody(BaseModel):
    text: str = Field(max_length=500)


class SwitchBody(BaseModel):
    on: bool


def _now() -> datetime:
    return datetime.now()


def _data_dir() -> Path:
    return Path(get_config().data_dir)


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


# Home adapts (L-general-2323): what use suggests; a GET, so asking writes nothing.
@router.get("/home/view")
def home_view(
    widgets: str = Query(default="", max_length=4000),
    tabs: str = Query(default="", max_length=600),
    locked: str = Query(default="", max_length=4000),
) -> dict:
    names = [n for n in widgets.split(",") if n]
    if adapt.ignoring():
        return {"order": names, "tab": None}
    data_dir, now = _data_dir(), _now()
    return {
        "order": adapt_home.widget_order(data_dir, names, now, locked.split(",")),
        "tab": adapt_home.default_tab(data_dir, now, tabs.split(","), None),
    }


@router.patch("/{source}/{item}")
def edit_item(source: str, item: str, body: TextBody, session: Session = Depends(get_session)) -> dict:
    return {"undo": _run(session, lambda: adapt.edit(session, source, item, body.text))}


@router.delete("/{source}/{item}")
def remove_item(source: str, item: str, session: Session = Depends(get_session)) -> dict:
    return {"undo": _run(session, lambda: adapt.remove(session, source, item))}


@router.post("/undo/{token}")
def undo_change(token: str, session: Session = Depends(get_session)) -> dict:
    _run(session, lambda: adapt.undo(session, token))
    return {"status": "ok"}


@router.post("/{source}/reset")
def reset_source(source: str, session: Session = Depends(get_session)) -> dict:
    changed, token = _run(session, lambda: adapt.reset(session, source))
    return {"changed": changed, "undo": token}
