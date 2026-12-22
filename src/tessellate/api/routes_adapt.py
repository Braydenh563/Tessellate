"""Settings, What it learned from you: one route over `ai/adapt.py`'s registry (L-world-class-2074)."""

from __future__ import annotations

import importlib
from datetime import datetime
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.ai import adapt, adapt_answers_use, adapt_feeds, adapt_home
from tessellate.core import clock
from tessellate.core.deps import get_config, get_session
from tessellate.entry import capture

# The route owns loading the built-in sources: `adapt` imports none, so the registry closes no import cycle.
adapt_sources = importlib.import_module("tessellate.ai.adapt_sources")

router = APIRouter(prefix="/adapt", tags=["adapt"])


class TextBody(BaseModel):
    text: str = Field(max_length=500)


class SignalBody(BaseModel):
    kind: str = Field(max_length=40, pattern=r"^[a-z_]+$")
    action: Literal["more", "less"]


class StepBody(BaseModel):
    step: Literal[-1, 1]


class SwitchBody(BaseModel):
    on: bool


def _now() -> datetime:
    return clock.wall()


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


@router.get("/reminder-hours")
def reminder_hours() -> dict:
    """The clock hours the person tends to act on reminders, for the Quick set menu (L-chat-2238)."""
    return {"hours": adapt_answers_use.suggested_hours()}


@router.put("/switch")
def switch(body: SwitchBody) -> dict:
    return {"on": adapt.set_on(body.on)}


@router.get("/quiet")
def quiet() -> dict:
    """For the page's own nudges: is this a learned (or set) quiet hour?"""
    return {"quiet": adapt_feeds.quiet()}


@router.post("/signal")
def signal(body: SignalBody) -> dict:
    undo = adapt_feeds.pace(body.kind, body.action)
    return {"kept": undo is not None, "undo": undo}


class RemovedBody(BaseModel):
    #: "category:<name>" or "tag:<name>", as the guess gave it.
    id: str = Field(pattern="^(category|tag):.", max_length=110)


@router.get("/capture/guess")
def capture_guess(session: Session = Depends(get_session)) -> list[dict]:
    """A new note's likely category and tags to offer it, each with why (L-general-2322); model off."""
    rows = adapt_sources.capture_guess()
    kept = capture.known_guesses(session, [row["id"] for row in rows])
    return [row for row in rows if row["id"] in kept]


@router.post("/capture/removed")
def capture_removed(body: RemovedBody) -> dict:
    """A guessed chip taken off: it is guessed less. `undo` puts it back."""
    return {"undo": adapt.keep_undo(adapt_sources.capture_removed(body.id))}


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


# An item's id may hold a slash (a category "Work/Home"), and a path parameter without `:path` stops at one.
@router.patch("/{source}/{item:path}")
def edit_item(source: str, item: str, body: TextBody, session: Session = Depends(get_session)) -> dict:
    return {"undo": _run(session, lambda: adapt.edit(session, source, item, body.text))}


@router.delete("/{source}/{item:path}")
def remove_item(source: str, item: str, session: Session = Depends(get_session)) -> dict:
    return {"undo": _run(session, lambda: adapt.remove(session, source, item))}


@router.post("/undo/{token}")
def undo_change(token: str, session: Session = Depends(get_session)) -> dict:
    _run(session, lambda: adapt.undo(session, token))
    return {"status": "ok"}


@router.post("/{source}")
def add_item(source: str, body: TextBody, session: Session = Depends(get_session)) -> dict:
    return {"undo": _run(session, lambda: adapt.add(session, source, body.text))}


@router.post("/{source}/{item:path}/adjust")
def adjust_item(source: str, item: str, body: StepBody, session: Session = Depends(get_session)) -> dict:
    return {"undo": _run(session, lambda: adapt.adjust(session, source, item, body.step))}


@router.post("/group/{group}/reset")
def reset_group(group: str, session: Session = Depends(get_session)) -> dict:
    changed, token = _run(session, lambda: adapt.reset_group(session, group))
    return {"changed": changed, "undo": token}


@router.post("/{source}/reset")
def reset_source(source: str, session: Session = Depends(get_session)) -> dict:
    changed, token = _run(session, lambda: adapt.reset(session, source))
    return {"changed": changed, "undo": token}
