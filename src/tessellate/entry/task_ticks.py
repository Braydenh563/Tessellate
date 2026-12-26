"""A reminder done or reopened ticks the task it names on its note.
"""

from __future__ import annotations
from fastapi import HTTPException
from sqlalchemy.orm import Session
from tessellate.core.save_lock import one_save_at_a_time
from tessellate.entry.schemas import EntryUpdate
from tessellate.entry import editing, manager_text, private_space, task_lines
from tessellate.repo.content import NOTES


def task_of_reminder(session: Session, reminder) -> None:  # noqa: ANN001
    """A one-off reminder completed or reopened ticks or unticks the task it
    names on its note, when the note has exactly that one task the other way.
    Quiet when there is none: most reminders are not tasks."""
    if not reminder.entry_id or reminder.recurring not in (None, "none"):
        return
    done = bool(reminder.done)
    try:
        with one_save_at_a_time("entry", reminder.entry_id):
            entry = NOTES.writable(session, reminder.entry_id)
            if entry.is_private:
                return
            text = manager_text.readable_content(entry)
            wanted = task_lines.key(reminder.text or "")
            same = [t for t in task_lines.flat(task_lines.parse(text)) if t["done"] != done and task_lines.key(t["text"]) == wanted]
            if len(same) != 1:
                return
            editing.update(session, entry, EntryUpdate(content=task_lines.tick(text, same[0]["line"], same[0]["text"], done)))
    except (HTTPException, LookupError, private_space.NeedsKey):
        return
