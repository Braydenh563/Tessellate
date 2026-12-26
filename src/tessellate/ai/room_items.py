"""What is still to do about one name: the open items on its page (`api/routes_entities.py`) and the answer to "what do I
still need for the seed library" (`ai/room_ask.py`). One reader, so the two cannot disagree."""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from tessellate.ai.study import note_title
from tessellate.core import task_line
from tessellate.core.database import Entity
from tessellate.entry import people_names, task_lines
from tessellate.repo import reminders as reminders_repo

#: WORLD_CLASS B4: what makes the page a person's or a project's.
MOST = 30
#: A markdown task line, the shape the editor writes (`entry/meetings.py`).
TASK = re.compile(task_line.head() + r"[ \t]*(.*)$")


def note_name(content: str) -> str:
    """What a note is called beside a line of its own: cut at a word, never in one."""
    return note_title(content, size=60) or "Untitled note"


def names_line(line: str, names: people_names.Names) -> bool:
    """Whether a line says one of the names, or `@` and its first word (the
    app's way of naming the owner of a task: "Sam Lee" is written `@Sam`)."""
    if names.first(line):
        return True
    return any(m.casefold() in names.firsts for m in re.findall(r"(?<![\w@])@([A-Za-z][\w.'-]{0,39})", line))


def open_items(session: Session, entity: Entity, notes: dict, names: people_names.Names, parts: dict) -> list[dict]:
    """The unticked tasks in its notes, the reminders on them, and every other reminder saying its name (`parts`,
    `rooms.gather`): the soonest first, then the ones with no day.
    A person's page keeps only the task lines and reminders that name them: a meeting note
    that names Sam holds ten tasks, and two are Sam's; a project's notes are
    about the project, so every open task in them is the project's."""
    only_named = entity.kind == "person"
    items = tasks(notes, names, only_named)
    items += [
        {"kind": "reminder", "id": r.id, "entry_id": r.entry_id, "text": r.text, "due_at": r.due_at.isoformat()}
        for r in _dated(items, reminders_repo.open_on_notes(session, list(notes)))
        if not only_named or names_line(r.text, names)
    ]
    have = {item.get("reminder_id") or (item["id"] if item["kind"] == "reminder" else None) for item in items}
    items += [
        {"kind": "reminder", "id": r["id"], "entry_id": None, "text": r["title"], "due_at": r["at"]}
        for r in parts["reminders"]["items"]
        if not r["done"] and r["id"] not in have
    ]
    return sorted(items, key=lambda item: item.get("due_at") or "~")[:MOST]


def tasks(notes: dict, names: people_names.Names, only_named: bool, done: bool = False) -> list[dict]:
    """The unticked task lines (or the ticked ones), newest note first, each with its line so it can be ticked from the page."""
    items: list[dict] = []
    for entry in sorted(notes.values(), key=lambda e: e.created_at, reverse=True):
        title = note_name(entry.content or "")
        for number, line in enumerate((entry.content or "").split("\n")):
            m = TASK.match(line.rstrip("\r"))
            text = " ".join(m.group(2).split()) if m and (m.group(1) != " ") is done else ""
            if text and (not only_named or names_line(text, names)):
                items.append({"kind": "task", "entry_id": entry.id, "title": title, "text": task_lines.shown(text) or text, "line": number})
    return items


def _dated(items: list[dict], reminders: list) -> list:
    """Gives each task the day its own reminder has, and returns the reminders that are nobody's task: a task with a
    day has a reminder in its own words, and that is one thing to do, said once."""
    asked = {(item["entry_id"], item["text"].casefold()): item for item in items}
    alone = []
    for r in reminders:
        if (task := asked.get((r.entry_id, task_lines.shown(r.text).casefold()))) is not None:
            task["due_at"] = r.due_at.isoformat()
            task["reminder_id"] = r.id
        else:
            alone.append(r)
    return alone
