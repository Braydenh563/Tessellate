"""Pay the insight and read routes' one-time costs once, off the request.

At 200 notes `/insights/patterns`, `/insights/day` and `/read` answer in 10 to
40 ms warm, but the first call of each took 0.8 s, 1.6 s and 0.1 to 1.5 s
(L-general-169): `inflect` built its engine on first use (1.1 s of
import until `realise._unchecked`), and the recogniser compiles its date and window patterns on first
use. Neither is per note, so `warm_code` spends them behind the lock screen
(`api/app.py` `_warm_routes`), once per process, and `warm` fills the existing
caches of the notes with the unlock (`_warm_reads`); nothing
new is cached per notebook. A lock
empties what was read of the notes, so the unlock after it reads them again
(`emptied`, L-general-8551).
"""

from __future__ import annotations

import importlib
import logging
import pkgutil
from collections.abc import Callable
from datetime import date, datetime, timedelta

from tessellate.core import afterunlock, jobs, lazyre, text_memo

logger = logging.getLogger(__name__)

#: `at`: how often the memories had been let go (`text_memo.times_forgotten`) when this last filled them.
_DONE: dict = {"ran": False, "at": None}

#: Enough notes for each Patterns rule to run its recogniser: the same shapes a notebook has.
_NOTES = [
    {"id": i + 1, "content": text, "created_at": (date(2026, 1, 5) + timedelta(days=7 * i)).isoformat(), "tags": ["golf"]}
    for i, text in enumerate(
        ("Played golf on Saturday. I want to learn guitar.", "Golf again after work. Went to the dentist on 3 March.", "Another round of golf on Sunday.", "Golf practice, then I plan to book the dentist.")
    )
]


def emptied() -> bool:
    """Whether what `warm` read of the notes has been let go since: a lock does that."""
    return _DONE["at"] is not None and _DONE["at"] != text_memo.times_forgotten()


#: The routes' own first readings, `(session, turns)` each: this module is below them, so they put themselves here.
READERS: list[Callable] = []


def warm_code() -> None:
    """What every answer needs and no note is read for, behind the lock screen (a second run costs 40 ms): the answer's own
    modules and patterns, the plural engine, the recogniser. The first question after a start paid for them, and it
    took 4.3 s at 2,000 notes (L-chat-8503)."""
    from tessellate import ai
    from tessellate.ai import insights, reading, realise

    turns = afterunlock.Turns()
    for module in pkgutil.iter_modules(ai.__path__):
        #: An engine loads when it is the one chosen, and an extra may not be installed.
        if module.name.endswith("_provider"):
            continue
        importlib.import_module(f"{ai.__name__}.{module.name}")
        turns.rest()
    lazyre.compile_ahead(turns.rest)
    realise.count_noun(2, "note")
    realise.count_noun(2, "box")
    insights.notebook(_NOTES, date(2026, 2, 20))
    reading.read("in 5 minutes", now=datetime(2026, 2, 20, 9, 0))


def _read_with(reader: Callable, session, turns: afterunlock.Turns) -> None:  # noqa: ANN001
    """One route's reading. One that fails is said in the log and costs its own first request, not every other's too."""
    try:
        reader(session, turns)
        session.rollback()  # each reading its own: one held for all of them kept the write-ahead log from being emptied
    except jobs.JobStopped:
        raise
    except Exception:  # noqa: BLE001  # the route itself still reads what it needs
        logger.warning("The read-ahead of %s did not finish; its first request reads instead.", reader.__module__, exc_info=True)


def warm(session_factory=None) -> None:  # noqa: ANN001
    """`warm_code`, then what is kept of the notes: every note's promises first, which any answer asks for, and the newest
    notes' facts in `factgraph`'s cache (built once per note revision, about 3 ms a note, so a cold
    `/insights/patterns` at 200 notes took 0.7 s). A failure leaves the first request to pay as before."""
    if _DONE["ran"] and not emptied():
        return
    with afterunlock.turn():
        _DONE.update(ran=True, at=text_memo.times_forgotten())
        try:
            warm_code()
            if session_factory is not None:
                from tessellate.ai import factgraph, insights, kept_numbers_store, promises
                from tessellate.core import read_scope

                turns = afterunlock.Turns()
                with session_factory() as session:
                    promises.read_ahead(session, turns)
                    for note in insights.recent_notes(session):
                        factgraph.facts(note)
                        turns.rest()
                    session.rollback()
                    #: About 0.4 ms a note holding a figure, once per process (`kept_numbers._READ`); no shut private space.
                    read_scope.rescope(session, read_scope.every_open_space(session))
                    kept_numbers_store.read_ahead(session, turns)
                    for reader in READERS:
                        _read_with(reader, session, turns)
        except jobs.JobStopped:
            _DONE.update(ran=False, at=-1)  # a restore, or Stop: the next unlock reads again (`emptied`)
            raise
        except Exception:  # noqa: BLE001  # a warm-up that fails changes nothing but the first request's time
            logger.debug("reads warm-up did not run; the first request builds them", exc_info=True)


def warm_in_background(session_factory) -> None:  # noqa: ANN001
    """Queue `warm` on the job pool, once until a lock empties it: a run already
    made queues nothing, so no second "Warming up" row reaches the history."""
    if _DONE["ran"] and not emptied():
        return
    jobs.enqueue("warm", warm, session_factory, name="the insight reads", dedupe_key="reads-warm")
