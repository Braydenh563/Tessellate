"""The audit log of the agent driving the screen (L-chat-990).

`find_on_screen` answers with places; the page walks them (`screen-driver.js`)
and reports each step here as it ends: shown, missing (the control was not
there) or stopped (the person stopped the run). One `audit_log` row a step,
read back by `GET /audit?entity_type=screen`. Only a catalogue place is
accepted, so this cannot be used to write arbitrary text into the log.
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
    steps: list[Step] = Field(min_length=1, max_length=screen_places.MAX_PLACES)


@router.post("/steps")
def log_screen_steps(body: Walk, session: Session = Depends(get_session)) -> dict:
    found = [(screen_places.known(step.name), step.outcome) for step in body.steps]
    if any(place is None for place, _ in found):
        raise HTTPException(status_code=422, detail="That is not a place in the app.")
    for place, outcome in found:
        events.record(session, "ai_screen", "screen", None, f"{_SAID[outcome]} {place.name}", {"place": place.key, "outcome": outcome}, ACTOR)
    session.commit()
    return {"logged": len(found)}
