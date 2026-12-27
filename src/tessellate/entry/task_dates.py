"""A note's dated tasks as reminders, for an import (L-general-12101): the due day another app wrote on the line
(`core/task_marks.py`), in the task's own words, which is what Tasks shows as its due time."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from tessellate.core import task_marks
from tessellate.entry import task_lines


def _at(when: str, now: datetime) -> tuple[datetime | None, str]:
    """The moment to remind and the repeat; none for a day gone by. Due today with no time is in an hour, today still."""
    from tessellate.ai.recognise_reminders import parse_reminder_text

    read = parse_reminder_text(f"Task {when}", now) or {}
    at = read.get("due_at")
    if at is None and when.startswith(now.date().isoformat()) and ":" not in when:
        soon = now + timedelta(hours=1)
        at = soon if soon.date() == now.date() else None
    if at is None:
        return None, "none"
    at = at if at.tzinfo else at.replace(tzinfo=now.tzinfo)
    return (at if at > now else None), read.get("recurring") or "none"


def reminders(body: str, now: datetime) -> tuple[list[dict], list[str]]:
    """`(the reminders a note's open dated tasks make, its open tasks due on a day gone by)`."""
    due, gone = [], []
    if not task_marks.MARK.search(body or ""):
        return due, gone
    for task in task_lines.flat(task_lines.parse(body)):
        when = "" if task["done"] else task_marks.when(body.split("\n")[task["line"]])
        words = task_lines.said(task["text"])
        if not when or not words:
            continue
        at, recurring = _at(when, now)
        if at is None:
            gone.append(words)
        else:
            due.append({"text": words, "due_at": at.astimezone(timezone.utc), "priority": task["priority"], "recurring": recurring})
    return due, gone
