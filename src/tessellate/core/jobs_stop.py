"""Stopping a kind of background work, or all of it at quit (was core/bgtasks.py).

Split out of `core/jobs.py` for its size cap; `jobs` re-exports every name, so
callers still say `jobs.cancel_kind` and `jobs.stop_all`. Nothing here starts
work, it only asks owners to stop.
"""

from __future__ import annotations

import importlib
import logging
from collections.abc import Callable

logger = logging.getLogger("tessellate.jobs")

# -- stopping a kind, or everything at quit (was core/bgtasks.py) -------------
#
# Two requests, one mechanism: *"allow the quitting/killing of background
# tasks as well"* (the panel listed eight kinds and offered Quit on two) and
# *"make sure that if the app is quit, all ai tasks and bg tasks stop as
# well"* (a pip install is a child process that outlives its parent, and a
# SearXNG build killed halfway leaves a half-written checkout). The kinds share
# no implementation, only the `kind` string `/tasks` reports, so the table is
# keyed on it and each canceller lives with the work it stops. They are named
# by dotted path and resolved on use, as `jobstore.resolve` does: those owners
# import this module, so a real import would close a cycle.
#
# A canceller takes the job's name, is safe to call when nothing runs
# (`stop_all` calls every one) and returns `(acted, message)`; `False` with a
# message is a normal answer. Nothing here kills a thread: a stop is a flag
# checked at the next boundary or a `terminate()` on a child process.

#: kind -> "module:function". `embeddings` is the warm-up: a download in it
#: stops after its file and nothing follows the load (L650); the load call
#: itself is the one step that cannot be interrupted, and the row says so.
CANCELLERS: dict[str, str] = {
    "embeddings": "tessellate.ai.embeddings:stop_warmup",
    "reindex": "tessellate.ai.model_manager:stop_reindex",
    "pull": "tessellate.ai.model_manager:stop_pulls",
    "autonomous": "tessellate.ai.autonomous:stop_pass",
    "extra": "tessellate.core.extras:cancel",
    "embedding-model": "tessellate.core.embedmodels:cancel",
    "embed-switch": "tessellate.core.embedswitch:cancel",
    "searxng": "tessellate.search.searxng_manager:cancel_install",
    "searxng-start": "tessellate.search.searxng_manager:cancel_start",
    "tidy-link-reasons": "tessellate.entry.tidy:cancel_link_reasons",
}

#: What the panel puts a Quit button on, derived from the table so it cannot drift.
CANCELLABLE_KINDS = frozenset(CANCELLERS)

#: Asked at quit after every kind: the autonomous scheduler (joined, so a pass
#: part-way through a write finishes it) and a SearXNG service this app started.
#: Each returns the kind it stopped, or "".
AT_QUIT = ("tessellate.ai.autonomous:stop_for_quit", "tessellate.search.searxng_manager:stop_for_quit")


def _resolve(path: str) -> Callable[..., object]:
    module, _, attr = path.partition(":")
    return getattr(importlib.import_module(module), attr)


def cancel_kind(kind: str, name: str = "") -> tuple[bool, str]:
    """Stop one kind of job. Returns (acted, message): never raises."""
    path = CANCELLERS.get(kind)
    if path is None:
        return False, "That job can't be stopped."
    try:
        return _resolve(path)(name)
    except Exception as exc:  # noqa: BLE001  # a failed stop is a message
        # `kind` arrives in a request body: untrusted text going into a log
        # line (CodeQL py/log-injection). A newline could forge a record in the
        # log Settings shows; a kind never legitimately holds one.
        safe_kind = kind.replace("\r", "").replace("\n", "")
        logger.warning("couldn't stop the %s job: %s", safe_kind, exc, exc_info=True)
        return False, "Couldn't stop that job, see Settings, Logs."


def stop_all() -> list[str]:
    """Stop every kind of background work; what was actually stopped. Called
    on the way out, so it is fast and never raises: a shutdown that hangs on a
    stuck job is the thing it exists to prevent."""
    stopped = [kind for kind in CANCELLERS if cancel_kind(kind)[0]]
    for path in AT_QUIT:
        try:
            if kind := _resolve(path)():
                stopped.append(kind)
        except Exception as exc:  # noqa: BLE001  # one stuck stopper must not keep the others running
            logger.warning("couldn't stop %s at quit: %s", path, exc)
    if stopped:
        logger.info("stopped background work at shutdown: %s", ", ".join(sorted(set(stopped))))
    return stopped
