"""A Confirm card's Confirm, and its Undo: what the page sends, checked against what was parked, then run."""

from __future__ import annotations

from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.ai import acts, commands, consent_store, frame_refs


class CommandRunBody(BaseModel):
    """A confirmed act's steps, or an act's undo steps (decision 38). `consent_id`
    is the card's own id: the steps parked under it run, in the card's words. `only`:
    the places still ticked on a card of separate suggestions, None for all of them."""

    consent_id: str | None = Field(default=None, max_length=40)
    only: list[int] | None = Field(default=None, max_length=60)
    steps: list[dict] = Field(default_factory=list, max_length=60)
    skipped: list[dict] = Field(default_factory=list, max_length=60)


def run(body: CommandRunBody, session: Session) -> dict:
    """Run what an act's card showed, after Confirm, or take it back (Undo).
    Only the steps `commands.RUNNABLE` names run, each through the agent's own tool door."""
    if not body.steps:
        raise HTTPException(status_code=400, detail="There is nothing to run.")
    if any(str(step.get("name") or "") not in commands.RUNNABLE for step in body.steps):
        raise HTTPException(status_code=404, detail="That names a step this app does not run from Chat.")
    if consent_store.was_spent(body.consent_id):
        raise HTTPException(status_code=409, detail="That card was already answered.")
    held = consent_store.peek(body.consent_id)
    if body.consent_id and not held:  # expired: the page's steps are not trusted once the parked card is gone
        raise HTTPException(status_code=409, detail="This offer has expired. Ask again to redo it.")
    if body.consent_id and not held.get("steps"):  # a parked tool or a form: these steps are not what it showed (L-general-3831)
        raise HTTPException(status_code=409, detail="That card is for a different action.")
    if body.only is not None and not acts.picked((held or {}).get("steps") or [], body.only):
        raise HTTPException(status_code=400, detail="Tick at least one to run.")
    done = acts.run_confirmed(session, body.steps, body.skipped, body.consent_id, body.only)
    return {"ok": done["ok"], "summary": done["summary"], "undo": done["undo"], "open": done.get("open"), "made": frame_refs.made(body.steps, done["undo"]) if done["ok"] else {}}
