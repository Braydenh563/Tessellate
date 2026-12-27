"""How many times each model was written, for every cache keyed on it (`core/database.py` hands `writes` on)."""

from __future__ import annotations

import threading
from collections import deque

from sqlalchemy import event, inspect
from sqlalchemy.orm import Session

#: Flushes that wrote each model, for this process. A cache keyed on
#: `max(updated_at)` alone serves a stale answer when two writes share a clock
#: tick (a pinned clock always does), so every such fingerprint carries this.
#: The count moves at the flush (this session reads its own write) and again at
#: the commit: a reader in another session that fingerprinted between the two
#: cached the old rows under the flush's count, which the commit retires
#: (review of PR 222). Request threads share it, hence the lock.
_writes: dict[type, int] = {}
_writes_lock = threading.Lock()
WRITTEN_MODELS = "tessellate_written_models"


def writes(model: type) -> int:
    """How many flushes and commits so far added, changed or deleted a `model` row."""
    return _writes.get(model, 0)


def writes_total(ignore: tuple[type, ...] = ()) -> int:
    """Flushes and commits that wrote any model (moves whenever the notebook does), less the `ignore`d models (L-general-675)."""
    return sum(n for model, n in tuple(_writes.items()) if model not in ignore)


def _bump_writes(models) -> None:  # noqa: ANN001
    with _writes_lock:
        for model in models:
            _writes[model] = _writes.get(model, 0) + 1


#: The tables a note is read from, and the column that says whose row it is.
_NOTE_ROWS = {"entries": "id", "entry_dates": "entry_id", "entry_revisions": "entry_id"}
WRITTEN_NOTES = "tessellate_written_notes"
#: On a bulk statement over one of those tables: the ids of the notes it writes, where the caller knows them.
NOTES_WRITTEN = "notes_written"
#: Each commit that wrote a note, with the notes (None: a bulk write that did not say which). A reader that fell
#: further behind than this reads every note again, as it did before.
_KEPT_COMMITS = 256
_note_commits: deque[tuple[int, frozenset[int] | None]] = deque(maxlen=_KEPT_COMMITS)
_last_commit = [0]


def note_commit() -> int:
    """The newest commit that wrote a note. Asked before the notes are read, so a commit in between is read twice, never missed."""
    return _last_commit[0]


def notes_written_since(commit: int) -> set[int] | None:
    """The notes written by every commit after `commit`, or None when that is not known and all are to be read."""
    with _writes_lock:
        after = [notes for number, notes in _note_commits if number > commit]
        if len(after) != _last_commit[0] - commit or None in after:
            return None
    return set().union(*after)


def _note_written(session, notes) -> None:  # noqa: ANN001
    session.info.setdefault(WRITTEN_NOTES, set()).update(notes)


@event.listens_for(Session, "after_flush")
def _name_written_notes(session, flush_context):
    for obj in (*session.new, *session.dirty, *session.deleted):
        column = _NOTE_ROWS.get(getattr(obj, "__tablename__", ""))
        if column:
            #: A row given to another note is both notes' change.
            history = inspect(obj).attrs[column].history
            _note_written(session, (n for n in (*history.unchanged, *history.added, *history.deleted) if n is not None))


@event.listens_for(Session, "before_flush")
def _count_writes(session, flush_context, instances):
    models = {type(obj) for obj in (*session.new, *session.dirty, *session.deleted)}
    _bump_writes(models)
    session.info.setdefault(WRITTEN_MODELS, set()).update(models)


#: An execution option for a bulk update no reader of the rows shows (a count of reads): it retires no cache.
UNCOUNTED = "uncounted_write"


@event.listens_for(Session, "do_orm_execute")
def _count_bulk_writes(execute_state):
    """A statement-level delete flushes no object, so the count above never saw it: Settings, Delete everything and
    the bin's purge left the chat answering from the notes just deleted. One that touched no row is no write."""
    if not (execute_state.is_update or execute_state.is_delete) or execute_state.execution_options.get(UNCOUNTED):
        return None
    result = execute_state.invoke_statement()
    if getattr(result, "rowcount", -1) != 0:
        models = {mapper.class_ for mapper in execute_state.all_mappers}
        _bump_writes(models)
        execute_state.session.info.setdefault(WRITTEN_MODELS, set()).update(models)
        if any(model.__tablename__ in _NOTE_ROWS for model in models):
            _note_written(execute_state.session, execute_state.execution_options.get(NOTES_WRITTEN, (None,)))
    return result


@event.listens_for(Session, "after_commit")
def _count_committed_writes(session):
    #: A savepoint's release says this too, and nothing is on disk for another session until the outer commit.
    if session.in_nested_transaction():
        return
    _bump_writes(session.info.pop(WRITTEN_MODELS, ()))
    notes = session.info.pop(WRITTEN_NOTES, None)
    if notes:
        with _writes_lock:
            _last_commit[0] += 1
            _note_commits.append((_last_commit[0], None if None in notes else frozenset(notes)))


@event.listens_for(Session, "after_rollback")
def _forget_uncommitted_writes(session):
    session.info.pop(WRITTEN_MODELS, None)
    session.info.pop(WRITTEN_NOTES, None)
