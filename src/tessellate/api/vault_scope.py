"""Who is asking: the ASGI layer that serves each request as the session its token names.

Its own module, not a route module: app.py installs it at import, and app import pays for
three route modules only (`tests/test_lazy_routes.py`). Moved out of `routes_auth_sessions.py`.
"""

from __future__ import annotations

from tessellate.api.routes_auth import MEDIA_COOKIE, MEDIA_COOKIE_PATHS, _media_tickets
from tessellate.core import vault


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
