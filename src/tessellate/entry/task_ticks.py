"""The box of a job marked done elsewhere, ticked in its note (`ai/one_tick.py`)."""

from __future__ import annotations

from collections.abc import Callable

from fastapi import HTTPException
from sqlalchemy.orm import Session

from tessellate.core.save_lock import one_save_at_a_time
from tessellate.entry.schemas import EntryUpdate
from tessellate.entry import editing, manager_text, private_space, task_lines
from tessellate.repo.content import NOTES


def tick_task(session: Session, entry_id: int, wordings: list[str], done: bool, same: Callable[[str, str], bool]) -> bool:
    """The note's one task that is one of `wordings`, the first that is one (or, by `same`, says so another way), ticked or unticked. False when
    there is none, two, it already is, or the note is private or gone: most jobs have no box."""
    try:
        with one_save_at_a_time("entry", entry_id):
            entry = NOTES.writable(session, entry_id)
            if entry.is_private:
                return False
            text = manager_text.readable_content(entry)
            tasks = list(task_lines.flat(task_lines.parse(text)))
            exact = ([t for t in tasks if task_lines.key(t["text"]) == task_lines.key(w)] for w in wordings)
            found = next(filter(None, exact), None) or [t for t in tasks if any(same(t["text"], w) for w in wordings)]
            #: One already as asked is the job's own box: another in like words is not ticked in its place.
            if len(found) != 1 or found[0]["done"] == done:
                return False
            editing.update(session, entry, EntryUpdate(content=task_lines.tick(text, found[0]["line"], found[0]["text"], done)))
            return True
    except (HTTPException, LookupError, private_space.NeedsKey):
        return False
