"""How many requests run at once, and how many connections they may hold.

Three settings in three files were never sized together (audit 1031 BK1, AR11):
sync routes run on anyio's worker threads (40), the engine used SQLAlchemy's
default pool (5 plus 10) and a 30 s wait, so the 16th of 24 parallel note
creations waited the full 30 s for a connection and answered a bare 500.

The rule here: **every worker thread can hold a connection**, so a request never
queues for one behind a request that is itself waiting (SQLite connections are
cheap; the file allows one writer and `busy_timeout` queues the rest). A pool
that is still exhausted after `POOL_TIMEOUT` is a busy notebook, 503 with
`Retry-After`, and `tests/test_concurrency_sizing_1031.py` holds the inequality.
"""

from __future__ import annotations

import functools
import threading
from collections.abc import AsyncIterator

from fastapi import HTTPException

#: anyio's worker-thread limit for sync routes (its own default, now stated).
WORKER_THREADS = 40
#: Connections kept open, and more allowed for a burst (background jobs and the
#: job pool hold sessions of their own beside the request threads).
POOL_SIZE = 40
POOL_OVERFLOW = 20
#: Seconds a request waits for a connection before it answers 503.
POOL_TIMEOUT = 5
#: Milliseconds a write waits for the file's one writer before it is refused ("The notebook is busy"). SQLite does not
#: queue the waiters, it lets each try again, so with many saves at once one can lose every turn: at 5 s the last of 24
#: notes saved together was refused on a slow computer (CI, 2026-12-23; 2.8 s on an idle one). No pass holds the writer
#: this long (`tests/test_write_lock_during_passes.py`), so a longer wait only turns a refusal into a save.
WRITE_WAIT_MS = 15_000
#: `Retry-After` on that 503.
RETRY_AFTER_SECONDS = 2
#: Model turns (chat answers) that may run at once. Each holds a worker thread for
#: the model's whole time, so past about 40 unrelated reads waited that long too
#: (L-general-676: 45 slow turns made `GET /entries` take 23 s). Under half the
#: threads keeps the rest for reads; over it a turn is told to wait (429).
MODEL_TURNS = 16


def _new_turns(count: int) -> threading.BoundedSemaphore:
    return threading.BoundedSemaphore(count)


_turns = _new_turns(MODEL_TURNS)


class TurnSlot:
    """One held model-turn slot; `release` is safe to call twice."""

    def __init__(self, turns: threading.BoundedSemaphore) -> None:
        self._turns, self._open, self._lock = turns, True, threading.Lock()

    def release(self) -> None:
        with self._lock:
            if not self._open:
                return
            self._open = False
        self._turns.release()


def take_turn() -> TurnSlot:
    """A slot for one model turn, or a 429 in plain words when all are in use."""
    if not _turns.acquire(blocking=False):
        raise HTTPException(
            status_code=429, detail="Still working on the last one.", headers={"Retry-After": str(RETRY_AFTER_SECONDS)}
        )
    return TurnSlot(_turns)


async def holding(slot: TurnSlot, lines: AsyncIterator[str]) -> AsyncIterator[str]:
    """`lines`, with `slot` given back when the stream ends, fails or is closed."""
    try:
        async for line in lines:
            yield line
    finally:
        slot.release()


#: Turns that may be in their retrieval (`chat_service._prepare`) at once (L-general-2206). It is CPU work in
#: Python, so every turn past the second only took the interpreter from the other requests: 4 concurrent
#: chats made `GET /statistics` 2.4 s (idle 0.04 s) at 1,200 notes. The rest wait their turn; a turn's
#: model time is outside the gate, so a slow model does not hold it.
PREP_SLOTS = 2
_prep = threading.BoundedSemaphore(PREP_SLOTS)


def prepping(function):  # noqa: ANN001, ANN201
    """`function` run inside the retrieval gate (`PREP_SLOTS` at a time; the others wait)."""

    @functools.wraps(function)
    def gated(*args, **kwargs):  # noqa: ANN002, ANN003, ANN202
        with _prep:
            return function(*args, **kwargs)

    return gated


def apply_worker_limit() -> None:
    """Set anyio's worker-thread limit to `WORKER_THREADS` (called from the
    app's lifespan, on the running loop, so the number the pool was sized for
    is the number in force rather than a library default)."""
    import anyio.to_thread

    anyio.to_thread.current_default_thread_limiter().total_tokens = WORKER_THREADS
