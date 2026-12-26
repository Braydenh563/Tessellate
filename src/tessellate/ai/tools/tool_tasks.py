"""`list_tasks` and `edit_tasks`: the checklist lines of the notes, for the agent and MCP clients (L-general-1007).

The surface is the Tasks tab's (`api/routes_note_tasks.py`, `entry/task_lines.py`): a task is a `- [ ]` line of a note,
found by its words. A write is the note's own `edit_note` (its stale check, revision, re-index and Undo), so a tick said
in chat and a tick pressed in the tab are one kind of edit. A private note or a board is refused as everywhere else, and
a task is never made up: a tick that matches no line, or two, is an error that names what did match."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai.tools._common import ToolError, ToolSpec, _readable, _require_note
from tessellate.ai.tools.tool_read import _named
from tessellate.core import first_line
from tessellate.core.database import Entry
from tessellate.entry import manager, manager_text, task_lines
from tessellate.repo import reminders as reminder_repo

ACTIONS = ("add", "tick", "untick", "park", "unpark", "rename", "delete", "priority")
#: Notes one list answers, and tasks one note shows; a notebook can hold hundreds of boxes.
LIST_NOTES = 15
LIST_TASKS = 40


def _status(task: dict, parked: bool) -> str:
    return "done" if task["done"] else "someday" if parked or task["someday"] else "open"


def _list_tasks(session: Session, args: dict) -> dict:
    """Open tasks by default, grouped by note; `status` widens it, `note_id` narrows it to one note."""
    wanted = str(args.get("status") or "open").lower()
    if wanted not in ("open", "done", "someday", "all"):
        raise ToolError("status is open, done, someday or all")
    if args.get("note_id") is not None:
        entries = [_require_note(session, args)]
    else:
        entries = list(
            session.scalars(
                select(Entry)
                .where(Entry.is_deleted == False, Entry.is_private == False, Entry.is_board == False, Entry.archived_at.is_(None), Entry.content.like("%[%]%"))  # noqa: E712
                .order_by(Entry.updated_at.desc(), Entry.id.desc())
            )
        )
    notes, total, shown = [], 0, 0
    for entry in entries:
        text = manager_text.readable_content(entry)
        tasks = task_lines.parse(text)
        if not tasks:
            continue
        parked = task_lines.SOMEDAY_TAG in manager.entry_tags(entry)
        rows = [{"text": t["text"], "status": _status(t, parked)} for t in task_lines.flat(tasks)]
        rows = [r for r in rows if wanted == "all" or r["status"] == wanted]
        total += len(rows)
        if rows and len(notes) < LIST_NOTES and shown < LIST_TASKS * 2:
            text = _readable(entry)  # marks the turn when an imported note's words go in (SEC-02)
            notes.append({"note_id": entry.id, "title": task_lines.shown(first_line.unmarked(text))[:80], "tasks": rows[:LIST_TASKS], "more": max(0, len(rows) - LIST_TASKS)})
            shown += min(len(rows), LIST_TASKS)
    return {"tasks": notes, "count": total, "status": wanted, "note": "" if len(notes) < LIST_NOTES else f"Only the first {LIST_NOTES} notes are shown; pass note_id for one note."}


def _match(text: str, words: str) -> dict:
    """The one task whose words are `words` (whole words first, then a part of them), or the error that names what matched."""
    wanted = " ".join(str(words or "").split()).casefold()
    if not wanted:
        raise ToolError("task is the words of the task line")
    flat = list(task_lines.flat(task_lines.parse(text)))
    hits = [t for t in flat if t["text"].casefold() == wanted] or [t for t in flat if wanted in t["text"].casefold()]
    if len(hits) != 1:
        raise ToolError(
            f"No task in that note matches “{wanted[:60]}”" if not hits else f"{len(hits)} tasks match “{wanted[:60]}”: " + "; ".join(t["text"][:40] for t in hits[:5]) + ". Say more of the words."
        )
    return hits[0]


def _complete_reminder(session: Session, entry: Entry, words: str) -> None:
    """The Tasks tab's tick also completes a one-off reminder worded as the task."""
    wanted = task_lines.shown(words).casefold()
    for reminder in reminder_repo.open_on_notes(session, [entry.id]):
        once = not reminder.recurring or reminder.recurring == "none"
        if once and (reminder.text or "").strip().casefold() == wanted:
            reminder_repo.complete(session, reminder, 0)
    session.commit()


def _added(before: str, args: dict) -> tuple[str, str, str]:
    """The note with the new task, its words and the card's glyph and verb."""
    under = None
    if args.get("under"):
        parent = _match(before, args["under"])
        under = (parent["line"], parent["text"])
    words = " ".join(str(args.get("text") or "").split())
    return task_lines.add(before, words, under), words, "ph:list-plus Added the task"


def _rename(before: str, task: dict, args: dict) -> tuple[str, str, str]:
    after = task_lines.rename(before, task["line"], task["text"], task_lines.shown(str(args.get("text") or "")))
    said = next(t["text"] for t in task_lines.flat(task_lines.parse(after)) if t["line"] == task["line"])
    return after, said, "ph:pencil-simple Renamed to"


def _changed(action: str, before: str, task: dict, args: dict) -> tuple[str, str, str]:
    """The note with one task changed, the words it now says and the card's glyph and verb."""
    line, words = task["line"], task["text"]
    if action == "rename":
        return _rename(before, task, args)
    if action == "delete":
        return task_lines.remove(before, line, words), words, "ph:trash Deleted"
    if action == "priority":
        level = str(args.get("priority") or "").lower()
        return task_lines.prioritise(before, line, words, level), words, f"ph:flag Set {level} priority on"
    if action in ("tick", "untick"):
        icon = "ph:check-square Ticked" if action == "tick" else "ph:square Unticked"
        return task_lines.tick(before, line, words, action == "tick"), words, icon
    icon = "ph:moon Parked" if action == "park" else "ph:sun Took out of someday"
    return task_lines.park(before, line, words, action == "park"), words, icon


def _edit_tasks(session: Session, args: dict) -> dict:
    from tessellate.ai.tools.tool_write import _edit_note

    action = str(args.get("action") or "").lower()
    if action not in ACTIONS:
        raise ToolError("action is one of " + ", ".join(ACTIONS))
    entry = _require_note(session, args)
    if entry.is_board:
        raise ToolError(f"Note #{entry.id} is a board, which has no task lines")
    before = manager_text.readable_content(entry)
    try:
        if action == "add":
            after, said, icon = _added(before, args)
        else:
            task = _match(before, args.get("task"))
            after, said, icon = _changed(action, before, task, args)
    except ValueError as exc:
        raise ToolError(str(exc)) from exc
    except LookupError as exc:
        raise ToolError("That task is no longer in the note.") from exc
    if after == before:
        raise ToolError(f"Nothing to change: “{said[:60]}” is already that way")
    result = _edit_note(session, {"note_id": entry.id, "content": after})
    if action == "tick":
        _complete_reminder(session, entry, said)
    result.update({"action": action, "task": said, "label": f"{icon} “{said[:60]}” in {_named(entry)}"})
    return result


LIST_TASKS_SPEC = ToolSpec(
    "list_tasks",
    "The checklist tasks in the notes, open ones by default. A task is a line like - [ ] buy milk.",
    {
        "type": "object",
        "properties": {"status": {"type": "string", "enum": ["open", "done", "someday", "all"]}, "note_id": {"type": "integer"}},
    },
    _list_tasks,
    skill_only=True,
)

EDIT_TASKS_SPEC = ToolSpec(
    "edit_tasks",
    "Add, tick, park, rename, delete or prioritise a checklist task. A task is named by its words.",
    {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": list(ACTIONS)},
            "note_id": {"type": "integer"},
            "task": {"type": "string", "description": "The words of the task (all but add)"},
            "text": {"type": "string", "description": "The new words (add, rename)"},
            "priority": {"type": "string", "enum": ["high", "low", "normal"]},
            "under": {"type": "string", "description": "Words of a task to add under (add)"},
        },
        "required": ["action", "note_id"],
    },
    _edit_tasks,
    skill_only=True,
)
