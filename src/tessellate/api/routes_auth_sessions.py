"""The session list routes of sign-in: which devices hold an open session, and ending one other than this.

Moved out of `routes_auth.py` whole (L624, a pure move); the routes keep their paths (`/auth/sessions`). 
"""

from __future__ import annotations

import hashlib

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field

from tessellate.api.routes_auth import (
    _SESSION_IDLE_TTL,
    _SESSION_MAX_AGE,
    _active_tokens,
    _forget_dead_tickets,
    _session_meta,
    _sweep_expired,
    _token_lock,
    require_unlock,
)
from tessellate.core import vault
from tessellate.core.config import ConfigManager
from tessellate.core.deps import get_config

router = APIRouter(prefix="/auth", tags=["auth"])


def session_id(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()[:16]


@router.get("/sessions", dependencies=[Depends(require_unlock)])
def list_sessions(
    limit: int = Query(default=200, ge=1, le=500),
    config: ConfigManager = Depends(get_config),
    x_auth_token: str | None = Header(default=None),
) -> dict:
    """Every open session, newest use first: which device, when it last did
    anything, and how long an idle one lasts (L-general-138)."""
    idle_ttl = config.get_preference("session_idle_ttl_minutes", _SESSION_IDLE_TTL // 60) * 60
    _sweep_expired(idle_ttl)
    with _token_lock:
        for gone in [t for t in _session_meta if t not in _active_tokens]:
            _session_meta.pop(gone, None)
        rows = [
            {
                "id": session_id(token),
                "device": (_session_meta.get(token) or {}).get("device", "Unknown device"),
                "where": "another device" if (_session_meta.get(token) or {}).get("elsewhere") else "this computer",
                "started_at": issued,
                "last_used_at": seen,
                "current": token == x_auth_token,
            }
            for token, (issued, seen) in _active_tokens.items()
        ]
    rows.sort(key=lambda row: -row["last_used_at"])
    return {
        "sessions": rows[:limit],
        "idle_minutes": idle_ttl // 60,
        "max_days": _SESSION_MAX_AGE // 86400,
    }


class SessionEndBody(BaseModel):
    id: str = Field(min_length=1, max_length=64)


@router.post("/sessions/end", dependencies=[Depends(require_unlock)])
def end_session(body: SessionEndBody, x_auth_token: str | None = Header(default=None)) -> dict:
    """End one other session. This one ends with Lock, so the button cannot
    sign the person who pressed it out by a slip."""
    with _token_lock:
        token = next((t for t in _active_tokens if session_id(t) == body.id), None)
        if token is None:
            raise HTTPException(status_code=404, detail="That session has already ended.")
        if token == x_auth_token:
            raise HTTPException(status_code=400, detail="This is the session you are using. Lock the app to end it.")
        _active_tokens.pop(token, None)
        _session_meta.pop(token, None)
        _forget_dead_tickets()
    vault.revoke([token])
    if not _active_tokens:
        vault.close()
    return {"ended": True, "active_sessions": len(_active_tokens)}
