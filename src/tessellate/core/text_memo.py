"""The caches in this process that hold what a note says, forgotten together.

A function kept by a note's text (`lru`), a bounded table of rows built from notes (`Rows`) and a memo of the last
answer (`register`) all outlive the note they read: a note made private is sealed in the database, and its words
stayed readable here until the app closed. Each cache names itself once, where it is made; `forget` empties them all.
It runs when a note, a document or a space is sealed (the session events at the foot of
`core/database_base.py`), when a session's key goes
(`core/vault.py`) and when the private spaces shut (`core/spacelock.py`), never cache by cache.

It imports the standard library only, so any module may use it, the composer's first answer included: the database
stays out of that import (engine probe P8).
"""

from __future__ import annotations

import functools
import threading
from collections import OrderedDict
from collections.abc import Callable
from typing import Any, NamedTuple, TypeVar

_F = TypeVar("_F", bound=Callable[..., Any])


class _Info(NamedTuple):
    hits: int
    misses: int
    maxsize: int
    currsize: int


_clears: list[Callable[[], Any]] = []
#: How many times everything here has been let go.
_forgotten = [0]


def register(clear: Callable[[], Any]) -> None:
    """`clear` empties one cache of note text; it runs on whichever thread seals or locks."""
    _clears.append(clear)


def lru(maxsize: int) -> Callable[[_F], _F]:
    """`functools.lru_cache` for a function kept by a person's words."""

    def kept(fn: _F) -> _F:
        cached = functools.lru_cache(maxsize=maxsize)(fn)
        register(cached.cache_clear)
        return cached  # type: ignore[return-value]

    return kept


class Rows:
    """The newest `maxsize` answers by key. Its own lock: `forget` comes from another thread, and a plain
    `OrderedDict` raises when a row goes between a read and its `move_to_end`."""

    def __init__(self, maxsize: int) -> None:
        self._rows: OrderedDict[Any, Any] = OrderedDict()
        self._maxsize = maxsize
        self._lock = threading.Lock()
        register(self.clear)

    def get(self, key: Any) -> Any:
        with self._lock:
            if key not in self._rows:
                return None
            self._rows.move_to_end(key)
            return self._rows[key]

    def put(self, key: Any, value: Any) -> Any:
        with self._lock:
            self._rows[key] = value
            self._rows.move_to_end(key)
            while len(self._rows) > self._maxsize:
                self._rows.popitem(last=False)
        return value

    def clear(self) -> None:
        with self._lock:
            self._rows.clear()

    def __len__(self) -> int:
        return len(self._rows)


def by_text(maxsize: int) -> Callable[[_F], _F]:
    """Keep a pure function's answer by its text's hash and length, so the text itself is not held in memory: for one
    asked of every note after each save, when a single note has changed. The answer is shared: never change it."""

    def kept(fn: _F) -> _F:
        rows, missed, asked = Rows(maxsize), [0], [0]

        def clear() -> None:
            rows.clear()
            missed[0] = asked[0] = 0

        @functools.wraps(fn)
        def read(text: str, *args: Any, **named: Any) -> Any:
            key = (hash(text), len(text or ""), args, tuple(named.items()))
            held = rows.get(key)
            asked[0] += 1
            if held is None:
                missed[0] += 1
                #: In a list, so an answer of None is kept too.
                held = rows.put(key, [fn(text, *args, **named)])
            return held[0]

        #: The same two questions `functools.lru_cache` answers, so a cache is watched one way whichever it is.
        read.cache_clear = clear  # type: ignore[attr-defined]
        read.cache_info = lambda: _Info(asked[0] - missed[0], missed[0], maxsize, len(rows))  # type: ignore[attr-defined]
        return read  # type: ignore[return-value]

    return kept


def times_forgotten() -> int:
    """A count that moves with each `forget`: what was filled at another count is gone (`ai/warm_reads.py`)."""
    return _forgotten[0]


def forget() -> None:
    """Empty every cache registered here."""
    _forgotten[0] += 1
    for clear in _clears.copy():
        clear()
