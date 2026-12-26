"""delete_reminder: a reminder to the recycle bin (L-chat-827).

The same move the Reminders tab's delete makes (`repo.reminders.move_to_bin`), so the
reminder is hidden and never fires, and `restore_reminder` brings it back with its id.
It was only a composer step (`bin_reminder`) before; that step is renamed to this tool, so there is one path."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai.tools._common import ToolError, ToolSpec, _clip, outside_reminder_clauses
from tessellate.core.database import Reminder
from tessellate.repo import reminders as reminder_repo


def _delete_reminder(session: Session, args: dict) -> dict:
    try:
        reminder_id = int(args["reminder_id"])
    except (KeyError, TypeError, ValueError):
        raise ToolError("Say which reminder: reminder_id.") from None
    # A private space's reminders read as missing to an outside agent, as in the lists.
    reminder = session.scalar(select(Reminder).where(Reminder.id == reminder_id, Reminder.deleted_at.is_(None), *outside_reminder_clauses(session)))
    if reminder is None:
        raise ToolError(f"No reminder with id {reminder_id}")
    named = f"“{_clip(reminder.text, 60)}”" if reminder.text else "that reminder"
    reminder_repo.move_to_bin(session, reminder)
    session.commit()
    return {
        "binned": reminder_id,
        "label": f"Cancelled reminder {named}",
        "undo": {"tool": "restore_reminder", "arguments": {"reminder_id": reminder_id}},
    }


DELETE_REMINDER_SPEC = ToolSpec(
    "delete_reminder",
    "Cancel a reminder by id. It goes to the bin and can be restored; the user confirms first.",
    {"type": "object", "properties": {"reminder_id": {"type": "integer"}}, "required": ["reminder_id"]},
    _delete_reminder,
    destructive=True,
)
