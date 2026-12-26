"""Interactive model calls go first (audit 2026-10-05, ARCH-09).

A local model runner serves one request at a time. The background work that
calls it (the night pass, entity extraction, captions, vision reading, a
background filing) used to start its next call whenever it was ready, so a chat
turn asked while an import of two hundred pictures was being captioned waited
behind as many of those calls as reached the runner first, with nothing on
screen to say why.

**Priority, not exclusion.** This is a counter of interactive calls in flight
(a chat turn holds it for its whole stream) and a wait for background work to
take *between* its calls: background work yields until no interactive call is
running, so a person waits at most for the one background call already in
flight. Nothing here holds a lock across a model call, so there is nothing to
deadlock: an interactive call never waits on this module, and a background
call that waits gives up after `MAX_YIELD_SECONDS` rather than starving.

**The app's load is left alone** (L-general-6457). Decorations and warm-ups a
page start asks for wait `QUIET_SECONDS` after the server's first sign-in, run
one at a time inside `deadline.background()`, and are cut the moment any other
chat call begins (`ai/provider_http.py` marks every one, so no caller has to).
A cut call says so (`gave_way`) and its owner asks again later.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from types import SimpleNamespace

#: The longest a background call waits for interactive ones to finish before
#: going anyway: a chat left streaming must not stop the night pass for ever.
MAX_YIELD_SECONDS = 120.0

#: How long after the first sign-in no background model work begins.
QUIET_SECONDS = 120.0

#: How soon a background call that gave way is tried again.
RETRY_SECONDS = 30.0

#: True inside `alone`: the calls that give way, rather than make others do so.
_background: ContextVar[bool] = ContextVar("background_model_call", default=False)

_condition = threading.Condition()
_interactive = 0
_one_background = threading.Lock()
_cuttable: set[threading.Event] = set()
_started_at: float | None = None
_clock = time.monotonic


def app_started() -> None:
    """The first sign-in of this server's run starts the quiet window. Later
    ones (a second device, a reload) do not: it would never end."""
    global _started_at
    if _started_at is None:
        _started_at = _clock()


def quiet_in() -> float:
    """Seconds of the quiet window left; 0 once background work may run."""
    if _started_at is None:
        return 0.0
    return max(0.0, QUIET_SECONDS - (_clock() - _started_at))


def in_background() -> bool:
    return _background.get()


def gave_way(stop: threading.Event) -> bool:
    """Was this background call cut, or refused, for another one?"""
    return getattr(stop, "gave_way", False)


def _cut(stop: threading.Event) -> None:
    stop.gave_way = True
    stop.set()


@contextmanager
def alone(stop: threading.Event, also: tuple = ()) -> Iterator[None]:
    """One background model call at a time, after any interactive one, its
    `stop` set when one begins (`deadline.background` is the way in). A flag in
    `stop` or `also` ends the wait; the call is then refused by its set flag."""
    events = (stop, *also)

    def stopped() -> bool:
        return any(event.is_set() for event in events)

    yield_to_interactive(stop=SimpleNamespace(is_set=stopped))
    held = False
    while not held and not stopped():
        held = _one_background.acquire(timeout=0.05)
    with _condition:
        _cuttable.add(stop)
        waiting = _interactive > 0
    if stopped():
        stop.set()
    elif waiting:
        _cut(stop)
    token = _background.set(True)
    try:
        yield
    finally:
        _background.reset(token)
        with _condition:
            _cuttable.discard(stop)
        if held:
            _one_background.release()


@contextmanager
def interactive() -> Iterator[None]:
    """Mark an interactive model call (a chat turn) as in flight."""
    global _interactive
    with _condition:
        _interactive += 1
        cut = list(_cuttable)
    for stop in cut:
        _cut(stop)
    try:
        yield
    finally:
        with _condition:
            _interactive -= 1
            _condition.notify_all()


def taken() -> bool:
    """Would a background call have to wait, for another one or a person's?"""
    return _one_background.locked() or busy()


def busy() -> bool:
    """Is an interactive call in flight right now?"""
    with _condition:
        return _interactive > 0


def yield_to_interactive(timeout: float = MAX_YIELD_SECONDS, stop: threading.Event | None = None) -> bool:
    """Wait, before a background model call, until no interactive call is in
    flight. True when the way is clear, False when it gave up (`timeout`, or
    `stop` set) and the caller goes ahead anyway."""
    with _condition:
        if stop is None:
            return _condition.wait_for(lambda: _interactive == 0, timeout=timeout)
        remaining = timeout
        while _interactive > 0 and remaining > 0 and not stop.is_set():
            step = min(0.1, remaining)
            _condition.wait(step)
            remaining -= step
        return _interactive == 0
