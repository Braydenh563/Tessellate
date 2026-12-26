"""The person's keyboard shortcuts, and which names they read (core/names.py), for the length of one request."""

from __future__ import annotations

from tessellate.core import names, shortcut_keys


class ShortcutScope:
    """Pure ASGI, as `VaultScope` is, so a sync route's threadpool and a streamed answer read it too."""

    def __init__(self, app) -> None:  # noqa: ANN001  # an ASGI app
        self.app = app

    async def __call__(self, scope, receive, send) -> None:  # noqa: ANN001  # ASGI
        sent = dict(scope.get("headers") or ()) if scope.get("type") == "http" else {}
        keys, named = sent.get(b"x-shortcuts", b""), sent.get(b"x-names", b"")
        if not keys and not named:
            await self.app(scope, receive, send)
            return
        with shortcut_keys.scope(keys.decode("latin-1")), names.scope(named == b"technical"):
            await self.app(scope, receive, send)
