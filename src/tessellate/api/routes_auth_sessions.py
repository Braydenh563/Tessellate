"""The session list routes of sign-in: which devices hold an open session, and ending one other than this.

Moved out of `routes_auth.py` whole (L624, a pure move); the routes keep their paths (`/auth/sessions`). 
"""

from __future__ import annotations

import hashlib

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field
from tessellate.core import vault
from tessellate.core.config import ConfigManager
from tessellate.core.deps import get_config
from tessellate.api.routes_auth import (
    _SESSION_IDLE_TTL,
    _SESSION_MAX_AGE,
    MEDIA_COOKIE,
    MEDIA_COOKIE_PATHS,
    _active_tokens,
    _media_tickets,
    _forget_dead_tickets,
    _session_meta,
    _sweep_expired,
    _token_lock,
    require_unlock,
)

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


class VaultScope:
    """Serve each request as the session its X-Auth-Token names.

    Pure ASGI rather than `BaseHTTPMiddleware`, so the context variable is set
    in the request's own task and everything under it (the threadpool a sync
    route runs in, a streaming body's iterator) reads the same session. What
    it grants is decided in `core/vault.py`; this only says who is asking.
    A request with no header is served as a session with no token, which is
    never granted anything.
    """

    def __init__(self, app) -> None:  # noqa: ANN001  # an ASGI app
        self.app = app

    async def __call__(self, scope, receive, send) -> None:  # noqa: ANN001  # ASGI
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return
        token = None
        cookie = ""
        for name, value in scope.get("headers") or ():
            if name == b"x-auth-token":
                token = value.decode("latin-1")
                break
            if name == b"cookie":
                cookie = value.decode("latin-1")
        #: A picture or file load (`<img src>`) sends the media cookie, never the header. The
        #: ticket names the session it was minted for, so those routes read as that session: a
        #: sealed picture then opens after Unlock instead of answering 423 forever (L-general-790).
        if token is None and cookie and scope.get("path", "").startswith(MEDIA_COOKIE_PATHS):
            ticket = next((p.partition("=")[2] for p in cookie.split("; ") if p.startswith(f"{MEDIA_COOKIE}=")), "")
            token = _media_tickets.get(ticket)
        with vault.request_scope(token):
            await self.app(scope, receive, send)
