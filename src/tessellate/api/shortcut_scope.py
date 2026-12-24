"""The person's keyboard shortcuts for the length of one request (core/shortcut_keys.py)."""

from __future__ import annotations

from tessellate.core import shortcut_keys


class ShortcutScope:
    """Pure ASGI, as `VaultScope` is, so a sync route's threadpool and a streamed answer read it too."""

    def __init__(self, app) -> None:  # noqa: ANN001  # an ASGI app
        self.app = app

    async def __call__(self, scope, receive, send) -> None:  # noqa: ANN001  # ASGI
        header = b""
        if scope.get("type") == "http":
            header = next((value for name, value in scope.get("headers") or () if name == b"x-shortcuts"), b"")
        if not header:
            await self.app(scope, receive, send)
            return
        with shortcut_keys.scope(header.decode("latin-1")):
            await self.app(scope, receive, send)
