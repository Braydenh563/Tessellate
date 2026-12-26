"""Notes the model never saw because it was busy get a second ask (L-general-871).

A note saved while the filing model is stalled or every slot is taken was filed
by words (or left unfiled) with no answer coming, and nothing asked again, so a
burst (an import, a paste, quick capture) reached the model for its first note
only. Such a note now stands in (`manager.STAND_IN`, as one whose model missed
its wait) and one job, deduplicated by `DEDUPE_KEY`, asks the model about the
stand-ins one at a time once it is free, `RETRY_ATTEMPTS` times at most. A
stand-in the model never answers settles to its words answer after
`STAND_IN_DEADLINE`, so no note stays "filing" for good. The same job runs once
per launch for the stand-ins a closed app left (`app.py`).
"""

from __future__ import annotations

import logging
import threading
from datetime import timedelta

from tessellate.ai import janitor, lexical_filing
from tessellate.core import clock, database_base, deadline, deps, jobs, model_gate
from tessellate.core.database import Entry, impersonate_workspace
from tessellate.entry import manager, manager_text
from tessellate.entry.filing_late import LateFiling

logger = logging.getLogger("tessellate.api.entries")

#: Times the model is asked about one stand-in before its words answer stands.
RETRY_ATTEMPTS = 3
#: How long a note may stand in before it settles to the words answer unasked.
STAND_IN_DEADLINE = timedelta(minutes=10)
DEDUPE_KEY = "retry-stand-ins"

#: (space, note id) -> real asks so far. In memory: a restart is a fresh
#: chance, and the deadline still ends it.
_attempts: dict[tuple[str, int], int] = {}
_lock = threading.Lock()


def queue() -> None:
    """One retry job at a time, however many notes ask for it."""
    jobs.enqueue("file-entry", retry_stand_ins, dedupe_key=DEDUPE_KEY)


def _queue_later() -> None:
    """The model is taken or cut this ask: queue again, never wait on the lane."""
    pending = _queue_later.timer
    if pending is None or not pending.is_alive():
        _queue_later.timer = jobs.timer(model_gate.RETRY_SECONDS, queue)


_queue_later.timer = None


def stand_ins_waiting() -> int:
    """How many notes are stand-ins. A count only: the launch asks it before
    queueing the retry, so a notebook with none shows no "Filing a note" row."""
    with deps.get_db().session() as session:
        return session.query(Entry).filter(Entry.filing_state == manager.STAND_IN).count()


def _waiting() -> list[tuple[str, int]]:
    with deps.get_db().session() as session:
        rows = session.query(Entry).filter(Entry.filing_state == manager.STAND_IN).order_by(Entry.id).all()
        return [(getattr(row, "workspace_id", "default") or "default", row.id) for row in rows]


def _age(entry) -> timedelta:  # noqa: ANN001
    made = entry.created_at
    made = clock.aware_utc(made)
    return database_base.utcnow() - made


def _settle_to_words(session, entry) -> None:  # noqa: ANN001
    """The model never answered: the words answer it stood in with is final."""
    unfiled = manager.category_name_for(session, entry) == manager.UNCATEGORISED
    entry.filing_state = "done" if unfiled else manager.WORDS_FILED
    session.commit()


def _ask(session, entry, workspace_id: str) -> bool:  # noqa: ANN001
    """One ask of the model; True when its answer was applied."""
    stand_in = manager.category_name_for(session, entry)
    content = manager_text.readable_content(entry)
    category, confidence, method = janitor._ask_llm(
        session, content, deps.get_model_manager(), deps.get_ollama(), deadline=janitor.filing_deadline()
    )
    if method != "llm" or lexical_filing.holds_sensitive(content, category) or lexical_filing.is_unsure(confidence):
        return False
    LateFiling(entry.id, workspace_id, content).apply(category, confidence, stand_in)
    return True


def _retry_one(workspace_id: str, entry_id: int) -> int:
    """Ask about one stand-in; 1 when the model was asked, else 0."""
    with deps.get_db().session() as session:
        with impersonate_workspace(session, workspace_id):
            entry = session.get(Entry, entry_id)
            if entry is None or entry.filing_state != manager.STAND_IN:
                return 0
            key = (workspace_id, entry_id)
            if _age(entry) > STAND_IN_DEADLINE or _attempts.get(key, 0) >= RETRY_ATTEMPTS:
                _attempts.pop(key, None)
                _settle_to_words(session, entry)
                return 0
            with _lock:
                _attempts[key] = _attempts.get(key, 0) + 1
            #: Background: one at a time, and a cut ask does not use up a try.
            with deadline.background() as stop:
                if _ask(session, entry, workspace_id):
                    _attempts.pop(key, None)
                elif model_gate.gave_way(stop):
                    _attempts[key] -= 1
                    _queue_later()
            return 1


def retry_stand_ins() -> int:
    """Ask the model again about every stand-in, one at a time, while it is
    free. Stops at the first sign the model is stalled (nothing is spent on
    notes it was not asked about). A note moved by hand or stopped in the
    meantime keeps its place (`_LateFiling.apply`). Returns how many asks."""
    asked = 0
    for workspace_id, entry_id in _waiting():
        if janitor._stalled(deps.get_ollama()) and not _expired(workspace_id, entry_id):
            continue
        #: The model lane is one wide: waiting here held every new note's filing.
        if model_gate.taken() and not _expired(workspace_id, entry_id):
            _queue_later()
            continue
        try:
            asked += _retry_one(workspace_id, entry_id)
        except Exception:
            logger.warning("couldn't retry the filing of entry %s", entry_id, exc_info=True)
    return asked


def _expired(workspace_id: str, entry_id: int) -> bool:
    """A stand-in past its deadline settles even while the model is stalled."""
    with deps.get_db().session() as session:
        with impersonate_workspace(session, workspace_id):
            entry = session.get(Entry, entry_id)
            return entry is not None and _age(entry) > STAND_IN_DEADLINE
