"""Launch work that waits for the first unlock (INBOX 1492).

The owner's lag log: `/auth/unlock` 5072 ms, `/models/status` 3743 ms. Both
answered while the launch's own work (the search model's load, the speller's
lists, the day's housekeeping and backup, the jobs the last run left queued)
was still using the cores and the interpreter, because that work started at
launch and the lock screen can sit open for as long as a person takes to type.
So a launch with a password to give does that work after the first token has
been issued and the answer has gone, not before: `arm()` at launch,
`defer(name, fn)` for each piece, `fire()` where a token is issued
(`routes_auth._issue_token`). A launch with no password (a first run, a test)
is never armed and `defer` runs the piece at once, as it always did.

Leaf module: nothing here imports the app, so the dependency container and the
auth routes can both reach it.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager

from tessellate.core import jobs

logger = logging.getLogger("tessellate.afterunlock")

#: How long after the token the after-unlock work waits, so the answer, the
#: browser's first burst of requests and the first paint go through first.
SETTLE_SECONDS = 1.5
#: **Then it waits for the burst to end** (lane LG, the owner's Windows log:
#: `/utilities/units` 3115 ms and `/models/status` 4556 ms at boot, both cheap
#: here). A slower machine's first burst outlasts a fixed 1.5 s, so the search
#: model's load and the housekeeping landed on it. The work starts once no
#: request has held a session for `QUIET_SECONDS`, and at the latest after
#: `QUIET_CAP_SECONDS`, so a page that polls cannot hold it off for ever.
#: 2.5 s, as the search model's own wait: the boot asks in two waves with about
#: a second between them, and at 1.0 the work began just before the second.
QUIET_SECONDS = 2.5
QUIET_CAP_SECONDS = 12.0
QUIET_POLL_SECONDS = 0.05

#: **A request never waits behind a warm-up** (L-general-5706: the owner's `/most-opened` 3,003 ms and
#: `/statistics` 3,682 ms while the start-up work ran). Each piece of that work takes `turn()`, so one runs at a
#: time, and none begins while a request is being answered or arrived within `CALM_SECONDS`. `LONGEST_HOLD`
#: keeps a page that polls from holding a piece off for ever.
CALM_SECONDS = 1.0
#: Behind the lock screen the calm is this short: a second after each of its own requests left the imports to the
#: first page, whose small reads then paid for them (`/backups/integrity` 127 to 647 ms).
LOCKED_CALM_SECONDS = 0.15
LONGEST_HOLD = 12.0
#: When the last request arrived (`time.monotonic`; 0 before any), written by `ai.embeddings.note_request`, and
#: how many have no answer begun yet, counted by `api.app_guards.RequestPulse` on the event loop.
pulse = {"at": 0.0, "waiting": 0}
#: One start-up job at a time. **No route may take this**: it is held for as long as a job's piece runs.
_turn = threading.RLock()

_lock = threading.Lock()
_state = {"armed": False, "fired": False}
_pending: list[tuple[str, Callable[[], None], bool]] = []
#: What any later unlock may have to do again: a name, whether it is due now, and the work.
_again: list[tuple[str, Callable[[], bool], Callable[[], None], bool]] = []


def arm(held: bool = True) -> None:
    """The launch has a password: hold the work until someone unlocks. A
    launch without one passes `False`, so an earlier app in the same process
    cannot leave it waiting for an unlock that never comes."""
    with _lock:
        _state["armed"] = held
        _state["fired"] = False
        _pending.clear()
        _again.clear()


def disarm() -> None:
    """The launch has no password: hold nothing. An app built in the same
    process after one that armed (the suite builds many) would otherwise
    inherit the hold and never run its launch work."""
    with _lock:
        _state["armed"] = False
        _state["fired"] = False
        _pending.clear()
        _again.clear()


def armed() -> bool:
    """Whether work is being held (the tests and Settings, Logs read this)."""
    with _lock:
        return _state["armed"] and not _state["fired"]


def defer(name: str, run: Callable[[], None], *, gentle: bool = False) -> None:
    """Run `run` after the first unlock; at once when nothing is held. `gentle` work rests between its pieces (`Turns`),
    so it starts with the unlock and has no quiet to wait for: a question asked in the first seconds needs it."""
    with _lock:
        held = _state["armed"] and not _state["fired"]
        if held:
            _pending.append((name, run, gentle))
    if not held:
        run()


def again(name: str, due: Callable[[], bool], run: Callable[[], None], *, gentle: bool = False) -> None:
    """Run `run` after each unlock past the first for which `due()` is true: a lock empties what the launch's own
    work had filled (`core/text_memo.py`), and a second device's unlock empties nothing."""
    with _lock:
        _again.append((name, due, run, gentle))


def fire() -> None:
    """A token has been issued: release the held work after the settle. Safe
    to call on every unlock; past the first, only what is due again runs."""
    with _lock:
        first = _state["armed"] and not _state["fired"]
        _state["fired"] = True
        work = list(_pending)
        _pending.clear()
        if not first:
            work = [(name, run, gentle) for name, due, run, gentle in _again if due()]
    if work:
        jobs.thread("after-unlock", lambda: _run_all(work))


def _busy() -> int:
    """Requests holding a session now (`deps.requests_in_flight`). Imported here:
    this module stays a leaf at import time."""
    from tessellate.core import deps

    return deps.requests_in_flight()


def stirring() -> bool:
    """A request is being answered, or one arrived within the last `CALM_SECONDS` (`LOCKED_CALM_SECONDS` before the
    first unlock). Never while a request waits for the running jobs to end: to stand aside then is to hold it up."""
    if jobs.wanted_idle():
        return False
    if pulse["waiting"] > 0 or _busy():
        return True
    calm = LOCKED_CALM_SECONDS if armed() else CALM_SECONDS
    return pulse["at"] > 0 and 0 <= time.monotonic() - pulse["at"] < calm


@contextmanager
def only_waiting() -> Iterator[None]:
    """A request that holds its answer back until something happens (`/auth/lan-watch`, always open) is not one being
    answered. Counted as one it kept the app `stirring` for ever: every piece of launch work waited out its longest hold,
    and the insight reads of 46 notes took 115 s (L-general-12900). On the event loop only, like the count itself."""
    pulse["waiting"] -= 1
    try:
        yield
    finally:
        pulse["waiting"] += 1


def hold_for_calm(longest: float | None = None) -> None:
    """Wait while `stirring()`, at most `longest` seconds (`LONGEST_HOLD`)."""
    start = time.monotonic()
    longest = LONGEST_HOLD if longest is None else longest
    while stirring() and time.monotonic() - start < longest:
        time.sleep(QUIET_POLL_SECONDS)


@contextmanager
def turn() -> Iterator[None]:
    """One piece of start-up work: alone among them, begun in a calm moment."""
    while not _turn.acquire(timeout=QUIET_POLL_SECONDS):
        jobs.check_stop()  # Stop, a restore or Delete everything would wait for the one whose turn it is too
    try:
        hold_for_calm()
        yield
    finally:
        _turn.release()


class Turns:
    """Launch work in small pieces that a page never waits behind: call `rest` between them. It sleeps a moment after
    every few milliseconds of work, which lets a request in, and then while the app is `stirring`: `LONGEST` seconds
    at a time and `LONGEST_HOLD` in all, so one answer that takes minutes (a slow model's) does not stretch a second
    of work over them. One thread's Python work otherwise turned a 16 ms read into 250 ms and more for as long as it ran.
    A stopped job ends here (`jobs.JobStopped`)."""

    WORK, REST, LONGEST = 0.005, 0.002, 1.0

    def __init__(self) -> None:
        self._since = time.monotonic()
        self._left = LONGEST_HOLD

    def rest(self) -> None:
        jobs.check_stop()
        now = time.monotonic()
        if now - self._since < self.WORK:
            return
        time.sleep(self.REST)
        while stirring() and time.monotonic() - now < min(self.LONGEST, self._left):
            time.sleep(self.REST)
        self._since = time.monotonic()
        self._left -= self._since - now


def _wait_for_quiet() -> None:
    start = time.monotonic()
    quiet_since = start
    while time.monotonic() - start < QUIET_CAP_SECONDS:
        now = time.monotonic()
        try:
            busy = _busy()
        except Exception:  # noqa: BLE001  # no count to read: the settle alone stands
            logger.debug("launch work: no request count to read, starting after the settle", exc_info=True)
            return
        if busy:
            quiet_since = now
        elif now - quiet_since >= QUIET_SECONDS:
            return
        time.sleep(QUIET_POLL_SECONDS)


def _run_all(work: list[tuple[str, Callable[[], None], bool]]) -> None:
    _run([(name, run) for name, run, gentle in work if gentle])
    if rest := [(name, run) for name, run, gentle in work if not gentle]:
        time.sleep(SETTLE_SECONDS)
        _wait_for_quiet()
        _run(rest)


def _run(work: list[tuple[str, Callable[[], None]]]) -> None:
    for name, run in work:
        try:
            run()
        except Exception:  # noqa: BLE001  # one piece of launch work must not stop the next
            logger.warning("launch work %s failed after the unlock", name, exc_info=True)
