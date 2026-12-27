"""Session listeners whose work lives in modules a start does not load, registered before the app serves.

A listener registered while another thread flushes raises "deque mutated during iteration" (the
installed app's first-run password setup answered 500), and until its module loaded, the rule it
kept did not run at all: a binned meeting note kept its reminder.
"""

from __future__ import annotations

import sys

from sqlalchemy import event, inspect
from sqlalchemy.orm import Session

from tessellate.core.database import Entry


#: Every way a note goes to the bin or comes back (its own route, a tool, an undo, a sync) is a flush of `is_deleted`.
@event.listens_for(Session, "before_flush")
def _meeting_reminder_rests(session, flush_context, instances) -> None:  # noqa: ANN001
    for entry in [row for row in session.dirty if isinstance(row, Entry)]:
        if inspect(entry).attrs.is_deleted.history.has_changes():
            from tessellate.entry import meeting_reminder

            meeting_reminder.rest(session, entry)


@event.listens_for(Session, "after_commit")
def _remarks_are_built_again(session) -> None:  # noqa: ANN001
    #: Only once somebody has asked for them, so only once their module is here.
    if after_commit := getattr(sys.modules.get("tessellate.api.remarks_warm"), "after_commit", None):
        after_commit(session)
