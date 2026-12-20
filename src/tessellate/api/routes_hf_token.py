"""The Hugging Face token (L-general-735): a secret setting the model downloads send to huggingface.co.

It is kept in the keyring or an owner-only file and never sent back, so a page only learns "set". Undo and Redo
cannot carry the value, so the server remembers the token it replaced and `swap` trades the two.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from tessellate.api.this_computer import this_computer_only
from tessellate.core import deps
from tessellate.core.deps import get_session
from tessellate.entry.manager import log_action

router = APIRouter(prefix="/models", tags=["models"])

#: The token a save or removal replaced (this run only). Undo and Redo are the same swap.
_previous = [""]


class HfTokenBody(BaseModel):
    token: str = ""


@router.get("/hf-token")
def hf_token_status() -> dict:
    """Whether a Hugging Face token is saved. The token itself is never sent back."""
    return {"set": bool(deps.get_config().get_preference("hf_token", ""))}


@router.put("/hf-token", dependencies=[Depends(this_computer_only)])
def set_hf_token(body: HfTokenBody, session: Session = Depends(get_session)) -> dict:
    """Save or clear the token."""
    token = body.token.strip()
    if len(token) > 200 or any(c.isspace() for c in token):
        raise HTTPException(status_code=400, detail="That is not a Hugging Face token: it has no spaces and is under 200 characters.")
    config = deps.get_config()
    _previous[0] = config.get_preference("hf_token", "")
    config.set_preference("hf_token", token)
    log_action(session, "edited", "preferences", detail="hf_token " + ("saved" if token else "cleared"))
    return {"set": bool(token)}


@router.post("/hf-token/swap", dependencies=[Depends(this_computer_only)])
def swap_hf_token(session: Session = Depends(get_session)) -> dict:
    """Undo or redo the last change: trade the saved token with the one it replaced."""
    config = deps.get_config()
    now = config.get_preference("hf_token", "")
    config.set_preference("hf_token", _previous[0])
    _previous[0] = now
    log_action(session, "edited", "preferences", detail="hf_token " + ("saved" if config.get_preference("hf_token", "") else "cleared"))
    return {"set": bool(config.get_preference("hf_token", ""))}
