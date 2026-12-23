"""When a row a sync carries was last changed, for the tables nothing else says it of (L-general-3191, L-general-4797).

A sync takes the later of two changes, and a deletion only when the log names it. A Library file, a goal and a contact are
changed in many places (the app's own routes, the assistant's tools, the bars over a selection), so the time is written
here, where every one of them passes. Reading a picture's words in the background is not a change: only the columns the
other computer is told of count.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import event, insert, inspect, update

from tessellate.core import events
from tessellate.core.database import Contact, ContactInteraction, ContactNote, Goal, GoalItem, GoalNote, MediaUpload, Recording
from tessellate.core.database_base import stamp
from tessellate.core.database_models_more import AuditLog
from tessellate.core.filed import SEALED as FILED

_FILED = (*FILED, "category_id", "workspace_id")
#: Each table and the columns a sync carries.
WATCHED: dict[type, tuple[str, ...]] = {
    MediaUpload: ("original_name", "board_only", "date_taken", "gps_lat", "gps_lon", "rating", "flagged", "caption",
                  "caption_edited", "in_private_note", *_FILED),
    Recording: ("title", "markers", "segments", "entry_id", "source_id", "derived", "state", "deleted_at", *_FILED),
    Goal: ("title", "kind", "target_date", "done_at", "term", "repeat", "period_start", "history"),
    Contact: ("name", "description", "details", "fields", "birthday", "is_private", "workspace_id"),
}
#: Rows that are part of another one: (the table, its column naming that one, that table).
_PARTS = ((GoalItem, "goal_id", Goal), (GoalNote, "goal_id", Goal), (ContactInteraction, "contact_id", Contact))
#: Deleted for good with nothing in the log about it.
_UNSAID = {MediaUpload: "media", Goal: "goal"}


def _changed(mapper: Any, connection: Any, row: Any) -> None:
    state = inspect(row).attrs
    told = [name for name in WATCHED[type(row)] if name != "caption" or row.caption_edited]  # a model's caption is no change of its owner's
    if not state.updated_at.history.has_changes() and any(state[name].history.has_changes() for name in told):
        row.updated_at = stamp()


def _touch(connection: Any, model: type, row_id: int | None, now: datetime) -> None:
    table = model.__table__
    connection.execute(update(table).where(table.c.id == row_id).values(updated_at=now))


def _part(column: str, parent: type) -> Any:
    def changed(mapper: Any, connection: Any, row: Any) -> None:
        _touch(connection, parent, getattr(row, column), stamp())
    return changed


def _joined(mapper: Any, connection: Any, row: ContactNote) -> None:
    of = ContactInteraction.__table__
    _touch(connection, Contact, connection.scalar(of.select().with_only_columns(of.c.contact_id).where(of.c.id == row.interaction_id)), stamp())


def _deleted(kind: str) -> Any:
    def gone(mapper: Any, connection: Any, row: Any) -> None:
        connection.execute(insert(AuditLog).values(
            action="deleted", entity_type=kind, entity_id=row.id, actor=events.current_actor(), created_at=stamp()))
    return gone


def listen() -> None:
    """Once, when the models are loaded."""
    for model in WATCHED:
        event.listen(model, "before_update", _changed)
    for model, column, parent in _PARTS:
        for when in ("after_insert", "after_update", "after_delete"):
            event.listen(model, when, _part(column, parent))
    for when in ("after_insert", "after_delete"):
        event.listen(ContactNote, when, _joined)
    for model, kind in _UNSAID.items():
        event.listen(model, "after_delete", _deleted(kind))


listen()
