"""The suite never talks to a model server that happens to be running on this machine.

A test that builds the default client reaches Ollama's own port. With nothing there it is refused, as on CI; on a
machine with Ollama up (2026-12-26) the same tests held real chats of 25 to 60 seconds and unloaded the owner's model.
So the default ports are closed to the tests, unless the evals name one (`TESSELLATE_EVALS_URL`).
"""

from __future__ import annotations

import errno
import os
import socket
from urllib.parse import urlsplit

from tessellate.core import deps

_LOCAL = frozenset({"127.0.0.1", "localhost", "::1"})


def closed_ports() -> frozenset[int]:
    """The dialects' default ports, less the one an evals run names."""
    evals = urlsplit(os.environ.get("TESSELLATE_EVALS_URL", "")).port
    return frozenset(port for url in deps.DEFAULT_BASE_URLS.values() if (port := urlsplit(url).port) and port != evals)


def install() -> None:
    real = socket.socket.connect
    if getattr(real, "_no_model_server", False):
        return

    def connect(self, address):
        if isinstance(address, tuple) and address[0] in _LOCAL and address[1] in closed_ports():
            raise ConnectionRefusedError(errno.ECONNREFUSED, "Connection refused")
        return real(self, address)

    connect._no_model_server = True
    socket.socket.connect = connect
