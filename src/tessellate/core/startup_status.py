"""A single current-phase string, set by `create_app()` and read by the
desktop launcher's loading window (`__main__.py`).

Exists for one reason: for most of startup, uvicorn has not bound its
listening socket yet (`_wait_for_server`'s own docstring explains why), so
there is no HTTP endpoint the loading window could poll even if it wanted
one. But the launcher and `create_app()` run in the same process, the
server starts on a background thread, not a subprocess, so a plain
in-memory variable, guarded the same way any other cross-thread state in
this codebase is, reaches the launcher thread directly with no server, no
socket and no polling endpoint required.

Not meant for anything else: this is not a job-progress system for the API
(`core/logbuffer.py`/background-tasks already own that), just a single
"what is `create_app()` doing right now" string for the one reader that
needs it before there is any other way to ask.
"""

from __future__ import annotations

import threading
from collections.abc import Callable

_lock = threading.Lock()
#: Every phase of an ordinary start in the order they run, so the loading window can say how many are behind it.
#: A phase that is not listed (another program holds the file, a change to the notebook) is said and leaves the bar.
PHASES = (
    "Loading the app…",
    "Opening your notebook…",
    "Starting local services…",
    "Getting search ready…",
    "Starting the server…",
)
LOADING, OPENING, SERVICES, SEARCH, SERVING = PHASES
COPYING = "Keeping a copy of your notebook before the update changes it…"

_phase = "Starting…"
_failure = ""


def set_phase(text: str) -> None:
    global _phase, _failure
    with _lock:
        _phase, _failure = text, ""


def fail(text: str) -> None:
    """The start is over and this is why: the window says it at once instead of waiting out its timeout."""
    global _phase, _failure
    with _lock:
        _phase = _failure = text


def counted(changes: int) -> Callable[..., None]:
    """What Alembic calls after each change to the notebook's tables: the window says which of how many comes next.
    Nothing to say when there are none."""
    done = 0

    def say(**_kw: object) -> None:
        nonlocal done
        done += 1
        if done < changes:
            set_phase(f"Updating your notebook, change {done + 1} of {changes}…")

    if changes:
        set_phase(f"Updating your notebook, change 1 of {changes}…")
    return say


def finished(phase: str) -> int | None:
    """The share of the start's phases behind `phase`, counted and never guessed; None for one outside the list."""
    return PHASES.index(phase) * 100 // len(PHASES) if phase in PHASES else None


def get_failure() -> str:
    with _lock:
        return _failure


def get_phase() -> str:
    with _lock:
        return _phase
