"""The caches in this process that hold what a note says, forgotten together.

A function kept by a note's text (`lru`), a bounded table of rows built from notes (`Rows`) and a memo of the last
answer (`register`) all outlive the note they read: a note made private is sealed in the database, and its words
stayed readable here until the app closed. Each cache names itself once, where it is made; `forget` empties them all.
It runs when a note, a document or a space is sealed (the session events at the foot), when a session's key goes
(`core/vault.py`) and when the private spaces shut (`core/spacelock.py`), never cache by cache.

It imports nothing of the app, so any module may use it.
"""

from __future__ import annotations

import functools
import threading
from collections import OrderedDict
from collections.abc import Callable
from typing import Any, TypeVar

from sqlalchemy import event
from sqlalchemy import inspect as sa_inspect
from sqlalchemy.orm import Session

_F = TypeVar("_F", bound=Callable[..., Any])

_clears: list[Callable[[], Any]] = []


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


def forget() -> None:
    """Empty every cache registered here."""
    for clear in _clears.copy():
        clear()


#: `session.info` key: something was sealed in this transaction.
_SEALED_NOW = "sealed_now"


@event.listens_for(Session, "after_flush")
def _row_sealed(session, flush_context):  # noqa: ANN001, ANN202
    for obj in (*session.new, *session.dirty):
        if getattr(obj, "is_private", False) and sa_inspect(obj).attrs["is_private"].history.has_changes():
            session.info[_SEALED_NOW] = True


@event.listens_for(Session, "after_commit")
def _forget_sealed_words(session):  # noqa: ANN001, ANN202
    """After the commit, not at the seal: until then another request still reads the plain text, and keeps it."""
    if session.info.pop(_SEALED_NOW, False):
        forget()


@event.listens_for(Session, "after_soft_rollback")
def _seal_taken_back(session, previous_transaction):  # noqa: ANN001, ANN202
    session.info.pop(_SEALED_NOW, None)
