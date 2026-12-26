"""The browser's language and region for the length of one request.

Chat and Ask name a locale in their own request; every other page that shows a
sentence with a day in it (the Dashboard, Statistics, a reminder's question)
only has the header the browser sends with everything. Without it those
sentences were day first on a page whose own dates were month first.
"""

from __future__ import annotations

import re

#: The first language of the header, the one the page's own dates are drawn in: "en-US,en;q=0.9".
_FIRST = re.compile(r"\s*([A-Za-z]{2,3}(?:-[A-Za-z0-9]{1,8}){0,4})\s*(?:[,;]|$)")


class LocaleScope:
    """Pure ASGI, as `ShortcutScope` is, so a sync route's threadpool and a streamed answer read it too."""

    def __init__(self, app) -> None:  # noqa: ANN001  # an ASGI app
        self.app = app

    async def __call__(self, scope, receive, send) -> None:  # noqa: ANN001  # ASGI
        header = b""
        if scope.get("type") == "http":
            header = next((value for name, value in scope.get("headers") or () if name == b"accept-language"), b"")
        found = _FIRST.match(header.decode("latin-1"))
        if not found:
            await self.app(scope, receive, send)
            return
        from tessellate.ai import recognise_windows

        with recognise_windows._in_locale(found[1]):  # noqa: SLF001
            await self.app(scope, receive, send)
