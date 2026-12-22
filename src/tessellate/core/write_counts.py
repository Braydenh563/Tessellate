"""How many times each model was written, for every cache keyed on it (`core/database.py` hands `writes` on)."""

from __future__ import annotations

import threading

from sqlalchemy import event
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


@event.listens_for(Session, "before_flush")
def _count_writes(session, flush_context, instances):
    models = {type(obj) for obj in (*session.new, *session.dirty, *session.deleted)}
    _bump_writes(models)
    session.info.setdefault(WRITTEN_MODELS, set()).update(models)


#: An execution option for a bulk update no reader of the rows shows (a count of reads): it retires no cache.
UNCOUNTED = "uncounted_write"


@event.listens_for(Session, "do_orm_execute")
def _count_bulk_writes(execute_state):
    """`delete(Entry).where(...)` flushes no object, so the count above never saw it: Settings, Delete everything and
    the bin's purge left the chat answering from the notes just deleted. One that touched no row is no write."""
    if not (execute_state.is_update or execute_state.is_delete) or execute_state.execution_options.get(UNCOUNTED):
        return None
    result = execute_state.invoke_statement()
    if getattr(result, "rowcount", -1) != 0:
        models = {mapper.class_ for mapper in execute_state.all_mappers}
        _bump_writes(models)
        execute_state.session.info.setdefault(WRITTEN_MODELS, set()).update(models)
    return result


@event.listens_for(Session, "after_commit")
def _count_committed_writes(session):
    _bump_writes(session.info.pop(WRITTEN_MODELS, ()))


@event.listens_for(Session, "after_rollback")
def _forget_uncommitted_writes(session):
    session.info.pop(WRITTEN_MODELS, None)
