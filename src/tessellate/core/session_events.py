"""What modules outside the schema do as a session flushes, commits or runs a statement.

Many of them load after the app has begun to serve. SQLAlchemy keeps a class's listeners in one deque and walks it on every
flush, so a module registering its own while another request saved ended that save with "deque mutated during iteration".
Here SQLAlchemy is given one listener for each event, before any request (`core/database.py` imports this last); it walks a
tuple a late module replaces in one step, never a list that changes under it.
"""

from __future__ import annotations

import threading
from collections.abc import Callable

from sqlalchemy import event
from sqlalchemy.orm import Session

EVENTS = ("before_flush", "after_flush", "before_commit", "after_commit", "after_rollback", "after_soft_rollback",
          "after_transaction_end", "do_orm_execute")

_handlers: dict[str, tuple[Callable, ...]] = dict.fromkeys(EVENTS, ())
_adding = threading.Lock()


def on_session(name: str) -> Callable[[Callable], Callable]:
    """Call the function on every session's `name` event, in the order the functions were given. Its return value is not read:
    a statement hook that has to run the statement itself registers in `core`, with the schema."""
    if name not in _handlers:
        raise ValueError(f"no session event {name!r}: one of {', '.join(EVENTS)}")

    def add(handler: Callable) -> Callable:
        with _adding:
            _handlers[name] = (*_handlers[name], handler)
        return handler

    return add


def _walker(name: str) -> Callable:
    def walk(*args) -> None:  # noqa: ANN002
        for handler in _handlers[name]:
            handler(*args)

    return walk


def begin() -> None:
    """The one listener for each event: called once, by the schema, after its own."""
    for name in EVENTS:
        event.listen(Session, name, _walker(name))
