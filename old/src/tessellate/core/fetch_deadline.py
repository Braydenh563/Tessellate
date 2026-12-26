"""One time limit for a whole fetch, shared by everything that reads the web (L-general-3823).

A socket's timeout is for one read: it starts again at every byte, so a page that drips a byte
now and then holds a fetch for as long as it likes, in its headers (before there is a response
to look at) as well as its body. Looking at the clock between chunks does not help: `requests`
waits for a whole chunk.

    with fetch_deadline.within(15) as limit:
        ...                # any number of requests, redirects and reads

When the time is up, every connection opened inside the block, by this thread, is shut, which
ends the read at once, and the block raises `TookTooLong`, whatever the cut read said. That
matters for a page sent with no length: a cut one looks like a whole one.

The connections are learnt from the audit hook in `core/egress.py`, so it works for `requests`
and the standard library's clients alike. A native client (curl) is not seen there: it is given `left()`
as its own limit, and calls `limit.check()` as it reads. A name being looked up
cannot be interrupted, so a slow lookup can run past the limit by its own timeout, once: no
connection opens after it.
"""

from __future__ import annotations

import socket
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager

import requests

from tessellate.core import egress, jobs

#: How often a fetch that is over time is cut again: a connection being made as the time ran out
#: is not there to shut yet.
_AGAIN_SECONDS = 0.1

_active = threading.local()


class TookTooLong(requests.Timeout, TimeoutError):
    """The whole fetch took longer than its limit. A `requests.Timeout`, so a caller that already
    answers for a slow site answers for this."""


class Limit:
    """The time one block has, and the connections it opened."""

    def __init__(self, seconds: float):
        self._until = time.monotonic() + seconds
        self._done = threading.Event()
        self._lock = threading.Lock()
        self._sockets: list[socket.socket] = []

    def left(self) -> float:
        """Seconds left, never below nought."""
        return max(0.0, self._until - time.monotonic())

    def over(self) -> bool:
        return time.monotonic() >= self._until

    def check(self) -> None:
        if self.over():
            raise TookTooLong("the fetch took too long")

    def _opened(self, sock: socket.socket) -> None:
        self.check()
        # A duplicate, because TLS takes the first handle over (`detach`); shutting either ends both.
        copy = sock.dup()
        with self._lock:
            self._sockets.append(copy)

    def _watch(self) -> None:
        if self._done.wait(self.left()):
            return
        while True:
            with self._lock:
                for sock in self._sockets:
                    try:
                        sock.shutdown(socket.SHUT_RDWR)
                    except OSError:
                        pass  # not connected yet, or closed already
            if self._done.wait(_AGAIN_SECONDS):
                return

    def _finish(self) -> None:
        self._done.set()
        with self._lock:
            while self._sockets:
                self._sockets.pop().close()


def left() -> float | None:
    """Seconds left to the block this thread is in, or None outside one."""
    limits = getattr(_active, "limits", ())
    return min(limit.left() for limit in limits) if limits else None


def _on_connect(sock: socket.socket) -> None:
    for limit in getattr(_active, "limits", ()):
        limit._opened(sock)


egress.on_connect(_on_connect)


@contextmanager
def within(seconds: float) -> Iterator[Limit]:
    """Everything fetched in this block, by this thread, in `seconds` all told, or `TookTooLong`."""
    egress.install()  # the hook that sees connections; once per process
    limit, outer = Limit(seconds), getattr(_active, "limits", ())
    _active.limits = (*outer, limit)
    ending = jobs.timer(seconds, limit._watch)
    try:
        yield limit
    except TookTooLong:
        raise
    except Exception as exc:
        if limit.over():
            raise TookTooLong("the fetch took too long") from exc
        raise
    else:
        if limit.over():
            raise TookTooLong("the fetch took too long")
    finally:
        _active.limits = outer
        limit._finish()
        ending.cancel()
        ending.join(1.0)  # both flags are set, so it ends at once
