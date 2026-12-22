"""One backup at a time in this process (a double click, a second tab, the daily one).

Two at once chose the same free name and wrote the same `.partial` files, and most of them failed.
The second waits, then takes its own copy.
"""

from __future__ import annotations

import functools
import threading

_TURN = threading.Lock()


def alone(take):  # noqa: ANN001, ANN201
    @functools.wraps(take)
    def waited(*args, **kwargs):  # noqa: ANN002, ANN003, ANN202
        with _TURN:
            return take(*args, **kwargs)

    return waited
