"""What a web fetch says when the Offline lock is on (audit 2026-12-21, H5).

The lock's refusal is a PermissionError raised inside a socket call; left alone it reached a route as a 500, or
was read as "that address does not exist". A request names the lock instead, in the error type the caller handles.
"""

from __future__ import annotations

import functools

from tessellate.core import egress

SENTENCE = "The Offline lock is on, so nothing can be fetched from the internet. Turn it off in Settings, Privacy."
REASON = "offline_lock"


def check(error):  # noqa: ANN001, ANN201
    """Refuse a fetch that can only go to the internet while the lock is on."""
    if egress.offline_lock():
        raise error(SENTENCE, reason=REASON)


def says_when_locked(error):  # noqa: ANN001, ANN201
    """Decorate a search: the lock's refusal inside it becomes `error(SENTENCE)`."""

    def decorate(function):  # noqa: ANN001, ANN202
        @functools.wraps(function)
        def wrapped(*args, **kwargs):  # noqa: ANN002, ANN003, ANN202
            try:
                return function(*args, **kwargs)
            except egress.OfflineLockError as exc:
                raise error(SENTENCE, reason=REASON) from exc

        return wrapped

    return decorate
