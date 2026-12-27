"""Session rules whose work lives in a module a start does not load: kept from the first save, not from its first use.

A binned note kept its reminder until something else had loaded the module that holds the rule."""

from __future__ import annotations

from sqlalchemy import inspect

from tessellate.core.database import Entry
from tessellate.core.session_events import on_session


#: Every way a note goes to the bin or comes back (its own route, a tool, an undo, a sync) is a flush of `is_deleted`.
def _reminders_rest_with_their_note(session, flush_context, instances) -> None:  # noqa: ANN001
    for entry in [row for row in session.dirty if isinstance(row, Entry)]:
        if inspect(entry).attrs.is_deleted.history.has_changes():
            from tessellate.entry import reminder_events

            reminder_events.rest_with_note(session, entry)


def keep() -> None:
    """Called once, by the app as it loads."""
    on_session("before_flush")(_reminders_rest_with_their_note)
