"""Session rules whose work lives in a module a start does not load: kept from the first save, not from its first use.

A binned meeting note kept its reminder until something else had loaded `entry/meeting_reminder.py`."""

from __future__ import annotations

from sqlalchemy import inspect

from tessellate.core.database import Entry
from tessellate.core.session_events import on_session


#: Every way a note goes to the bin or comes back (its own route, a tool, an undo, a sync) is a flush of `is_deleted`.
def _meeting_reminder_rests(session, flush_context, instances) -> None:  # noqa: ANN001
    for entry in [row for row in session.dirty if isinstance(row, Entry)]:
        if inspect(entry).attrs.is_deleted.history.has_changes():
            from tessellate.entry import meeting_reminder

            meeting_reminder.rest(session, entry)


def keep() -> None:
    """Called once, by the app as it loads."""
    on_session("before_flush")(_meeting_reminder_rests)
