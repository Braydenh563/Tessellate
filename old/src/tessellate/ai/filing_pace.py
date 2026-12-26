"""How the filing model has been keeping up, per client (split from janitor.py, L-general-602).

Two memories, both keyed by the client itself, so a test's or a switched provider's fresh
client starts with a clean slate and nothing leaks between them: until when a model that
ran past a wait is left alone (`_stalled`), and how long its last filing answer took
(`model_ran_past`), which is what lets a save stop waiting for an answer that will be late.
"""

from __future__ import annotations

import logging
import time
import weakref

logger = logging.getLogger("tessellate.janitor")

_stalled_until: "weakref.WeakKeyDictionary[object, float]" = weakref.WeakKeyDictionary()
#: How long each client's last filing answer took, `inf` while one is still out.
_last_took: "weakref.WeakKeyDictionary[object, float]" = weakref.WeakKeyDictionary()


def _took_set(ollama: object, seconds: float) -> None:
    try:
        _last_took[ollama] = seconds
    except TypeError:  # a client that cannot be weakly referenced has no memory
        logger.debug("janitor: no timing memory for %r", type(ollama))


def model_ran_past(ollama: object, seconds: float) -> bool:
    """Whether this client's last filing answer took longer than `seconds`: a save that
    would wait that long for the next one waits for nothing (2.03 s per POST with a 6 s model)."""
    try:
        return _last_took.get(ollama, 0.0) > seconds
    except TypeError:
        return False


def _stalled(ollama: object) -> bool:
    try:
        return _stalled_until.get(ollama, 0.0) > time.monotonic()
    except TypeError:  # a client that cannot be weakly referenced is never skipped
        return False


def _stall_set(ollama: object, until: float | None) -> None:
    #: Keyed by the client itself, so a test's or a switched provider's fresh
    #: client starts with a clean slate and nothing leaks between them.
    try:
        if until is None:
            _stalled_until.pop(ollama, None)
        else:
            _stalled_until[ollama] = until
    except TypeError:  # a client that cannot be weakly referenced is never skipped
        logger.debug("janitor: no stall memory for %r", type(ollama))
