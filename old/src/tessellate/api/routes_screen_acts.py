"""The audit log of the agent driving the screen (L-chat-990).

`find_on_screen` answers with places; the page walks them (`screen-driver.js`)
and reports each step here as it ends: shown, missing (the control was not
there) or stopped (the person stopped the run). One `audit_log` row a step,
read back by `GET /audit?entity_type=screen`. Only a catalogue place is
accepted, and only as steps of a walk the tool issued, once each.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.ai import screen_places
from tessellate.core import events
from tessellate.core.deps import get_session

router = APIRouter(prefix="/screen-acts", tags=["screen-acts"])

ACTOR = "ai:find_on_screen"
_SAID = {"shown": "Showed", "missing": "Could not find", "stopped": "Stopped before"}


class Step(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    outcome: Literal["shown", "missing", "stopped"]


class Walk(BaseModel):
    walk: str = Field(min_length=1, max_length=40)
    steps: list[Step] = Field(min_length=1, max_length=screen_places.MAX_PLACES)


@router.post("/steps")
def log_screen_steps(body: Walk, session: Session = Depends(get_session)) -> dict:
    found = [(screen_places.known(step.name), step.outcome) for step in body.steps]
    if any(place is None for place, _ in found):
        raise HTTPException(status_code=422, detail="That is not a place in the app.")
    #: Only the steps of a walk the tool issued, each once (a session cannot forge rows).
    if not all(screen_places.claim(body.walk, place.name) for place, _ in found):
        raise HTTPException(status_code=422, detail="That walk is not one Atlas started.")
    for place, outcome in found:
        events.record(session, "ai_screen", "screen", None, f"{_SAID[outcome]} {place.name}", {"place": place.key, "outcome": outcome}, ACTOR)
    session.commit()
    return {"logged": len(found)}
