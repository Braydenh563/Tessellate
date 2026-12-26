"""The span digest's model call (L-timeline-2), out of routes_timeline.py for its size cap (L624).

The review of a brushed span is said by the model when one answers within
SPAN_MODEL_TIMEOUT, else by the composer; one call per span, kept by key.
"""

from __future__ import annotations

import logging
import threading

from tessellate.core import text_memo

#: The longest span a brush may ask about: a year and a day, the strip's own
#: longest reach (`/entries/daily`'s window has the same bound).
SPAN_DIGEST_MAX_DAYS = 366
#: The sheet lists the span's notes beside the review; past this many it lists
#: the oldest and `more` says how many were left out.
SPAN_NOTES_MAX = 200

#: Seconds the span sheet waits for the model before it shows the composed
#: review instead: the call runs inside a GET the sheet is waiting on, and a
#: cold or busy model would otherwise hold the sheet for minutes.
SPAN_MODEL_TIMEOUT = 8.0


SPAN_QUESTION = (
    "Today is {today}. Give me a short review of what I wrote from {start} to "
    "{end}, grouped by topic, calling out anything that looks important or "
    "unfinished. Each note shows the day it was written. Start with the review "
    "itself: no greeting, and no sentence announcing it."
)


def _span_said_by_model(notes: list[dict], first, last, now) -> str:  # noqa: ANN001
    """The model's review of the span's notes, or "" for the composer: no
    notes, no model running, or a call that failed or timed out (librarian
    answers those with its offline line, which is not a review)."""
    from tessellate.ai import librarian
    from tessellate.ai.answer_trim import trim_assistant_padding
    from tessellate.core import deps

    ollama = deps.get_ollama()
    if not notes or not ollama.is_running():
        return ""
    day = lambda d: f"{d.day} {d:%B %Y}"  # noqa: E731
    shown = notes[-30:]  # the newest 30, the weekly digest's cap; the budget trims further
    question = SPAN_QUESTION.format(today=day(now), start=day(first), end=day(last))
    rows = [{"content": n["content"], "category": n["category"], "written": n["created_at"][:10]} for n in shown]
    said, _thinking = librarian.answer(
        question, rows, deps.get_model_manager(), ollama,
        style=deps.get_config().get_preference("communication_style", "friendly"),
        persona_prompt=None, use_utility_model=True,
    )
    if said in (librarian.OFFLINE_MESSAGE, librarian.BUSY_MESSAGE, librarian.NO_RESULTS_MESSAGE):
        return ""
    return trim_assistant_padding(said)


#: One model call per span (review 5899369381): the call left running past
#: SPAN_MODEL_TIMEOUT is reused by the next open of the same span, and its
#: review is kept, keyed by the span's ends, what its notes say and today
#: (review 5907787263: an edited note, or "today" in the prompt moving on,
#: asks again). A call is dropped from the flights when it lands, read or not.
#: Small: one sheet is open at a time.
_SPAN_FLIGHTS: dict[tuple, object] = {}
_SPAN_SAID: dict[tuple, str] = {}
_SPAN_KEPT_MAX = 16
_SPAN_LOCK = threading.Lock()
text_memo.register(_SPAN_SAID.clear)


def _span_said_in_time(notes: list[dict], first, last, now) -> str:  # noqa: ANN001
    """`_span_said_by_model`, or "" when it takes longer than
    SPAN_MODEL_TIMEOUT or fails. On `jobs.future`, so the call is listed and a
    late one is left to finish, never joined; at most one runs per span."""
    from concurrent.futures import TimeoutError as FutureTimeout

    from tessellate.core import jobs

    key = _span_key(notes, first, last, now)
    started = False
    with _SPAN_LOCK:
        kept = _SPAN_SAID.get(key)
        if kept:
            return kept
        flight = _SPAN_FLIGHTS.get(key)
        if flight is None:
            flight = jobs.future("span digest", _span_said_by_model, notes, first, last, now)
            _SPAN_FLIGHTS[key] = flight
            started = True
    if started:
        #: Outside the lock: a call already done runs its callback here, at once.
        flight.add_done_callback(lambda done: _span_landed(key, done))
    try:
        return flight.result(timeout=SPAN_MODEL_TIMEOUT) or ""
    except FutureTimeout:
        return ""
    except Exception as exc:  # noqa: BLE001  # a failed call is the composer's turn
        logging.getLogger(__name__).info("span digest: the model call failed (%s); the composer writes it", exc)
        return ""


def _span_key(notes: list[dict], first, last, now) -> tuple:  # noqa: ANN001
    """The span's ends, a digest of each note's id, words and category, and today."""
    import hashlib

    said = hashlib.sha256()
    for n in notes:
        said.update(f"{n['id']}\x1f{n['category']}\x1f{n['content']}\x1e".encode())
    return (first, last, said.hexdigest(), now.date())


def _span_landed(key: tuple, flight) -> None:  # noqa: ANN001
    """A span call is done: off the flights, and its review kept when it said one."""
    try:
        said = flight.result() or ""
    except Exception:  # noqa: BLE001
        said = ""
    with _SPAN_LOCK:
        _SPAN_FLIGHTS.pop(key, None)
        if said:
            _SPAN_SAID[key] = said
            while len(_SPAN_SAID) > _SPAN_KEPT_MAX:
                _SPAN_SAID.pop(next(iter(_SPAN_SAID)))
