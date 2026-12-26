"""`POST /chat/form/submit`: a form card's values, run once (L-chat-2239)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.ai import commands, consent_store, forms, frame_refs
from tessellate.core import deps
from tessellate.core.config import user_now
from tessellate.core.deps import get_session

router = APIRouter()


class FormSubmitBody(BaseModel):
    """The card's id and a value per field."""

    consent_id: str = Field(max_length=40)
    values: dict = Field(default_factory=dict, max_length=60)


@router.post("/form/submit")
def submit_form(body: FormSubmitBody, session: Session = Depends(get_session)) -> dict:
    """Checked against the parked spec, then its act runs once, or an `ask`
    form's answers come back as the next turn's words."""
    held = consent_store.peek(body.consent_id)
    if not held or "form" not in held:
        raise HTTPException(status_code=409, detail="This form has expired or was already sent. Ask again to redo it.")
    try:
        clean = forms.values(held["form"], body.values)
        steps = forms.steps(held, clean, user_now(deps.get_config()).replace(tzinfo=None))
    except forms.Refused as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if consent_store.take(body.consent_id) is None:  # another press won
        raise HTTPException(status_code=409, detail="This form was already sent.")
    if not steps:
        consent_store.remember(body.consent_id, {"ok": True, "summary": "Sent.", "undo": []})
        return {"ok": True, "summary": "Sent.", "undo": [], "reply": forms.said(held["form"], clean)}
    done = commands.run(session, steps)
    if done["ok"]:
        consent_store.remember(body.consent_id, done)
        consent_store.note_latest(held["label"], done["undo"])
    made = frame_refs.made(steps, done["undo"]) if done["ok"] else {}
    return {"ok": done["ok"], "summary": done["summary"], "undo": done["undo"], "steps": steps, "reply": "", "made": made}
