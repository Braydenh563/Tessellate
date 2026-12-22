"""Tasks (L-general-992): the checklist lines of the notes, as one list.

`GET /note-tasks` reads every live note that holds a box and answers its tasks as
a tree, grouped by note (the project). The writes tick, add and park one
line, and save the note through the editor's own path (`editing.update`), so
a tick from here leaves a revision, re-indexes the note and can be undone
like any edit. The text logic is `entry/task_lines.py`.

A reminder on the note whose words are a task's is that task's due time:
ticking the task completes it here, and `task_of_reminder` ticks the task
when the reminder is completed.
"""

from __future__ import annotations

from datetime import timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.ai import promises_read
from tessellate.api.edit_conflicts import one_save_at_a_time
from tessellate.api.schemas import EntryUpdate
from tessellate.core import config, deps
from tessellate.core.database import Entry
from tessellate.core.deps import get_session
from tessellate.entry import editing, manager, manager_text, private_space, task_lines
from tessellate.repo import notes as notes_repo
from tessellate.repo import reminders as reminder_repo
from tessellate.repo.content import NOTES

router = APIRouter(prefix="/note-tasks", tags=["note-tasks"])


def _project(entry: Entry, text: str, due: dict[str, object]) -> dict | None:
    tasks = task_lines.parse(text)
    if not tasks:
        return None
    for task in task_lines.flat(tasks):
        reminder = due.get(task["text"].casefold())
        if reminder is not None and not task["done"]:
            task["reminder_id"] = reminder.id
            task["due_at"] = reminder.due_at.isoformat()
        elif reminder is None and not task["done"]:
            _day_in_words(task, entry)
    parked = task_lines.SOMEDAY_TAG in manager.entry_tags(entry)
    return {
        "entry_id": entry.id,
        "title": manager_text.display_title(text, 120),
        "someday": parked,
        "counts": task_lines.counts(tasks, parked),
        "tasks": tasks,
    }


def _day_in_words(task: dict, entry: Entry) -> None:
    """"by Friday" in a task's words is its due day, read on the note's own day
    as Promises reads it (audit b3)."""
    made = entry.created_at
    made = made if made.tzinfo else made.replace(tzinfo=timezone.utc)
    day = promises_read.timed(task["text"], made.astimezone(config.user_now(deps.get_config()).tzinfo))[1]
    if day is not None:
        task["due_day"] = day.isoformat()


def _due_by_words(session: Session, entry_ids: list[int]) -> dict[int, dict[str, object]]:
    """Per note: its open reminders by their words, the soonest kept."""
    out: dict[int, dict[str, object]] = {}
    for reminder in reminder_repo.open_on_notes(session, entry_ids):
        out.setdefault(reminder.entry_id, {}).setdefault((reminder.text or "").strip().casefold(), reminder)
    return out


def _one(session: Session, entry: Entry) -> dict:
    due = _due_by_words(session, [entry.id]).get(entry.id, {})
    project = _project(entry, manager_text.readable_content(entry), due)
    return project or {"entry_id": entry.id, "title": "", "someday": False, "counts": task_lines.counts([]), "tasks": []}


#: The notes one list reads, newest edit first; past it `more` is true and the counts are of these.
LIST_NOTES = 500


@router.get("")
def list_tasks(limit: int = Query(LIST_NOTES, ge=1, le=LIST_NOTES), session: Session = Depends(get_session)) -> dict:
    """`{projects, counts, more}`: the live notes with a box, newest edit first,
    `limit` of them at most. Private notes stay out, as they do from every list
    that is not theirs."""
    entries = notes_repo.with_task_boxes(session, limit + 1)
    more = len(entries) > limit
    entries = entries[:limit]
    due = _due_by_words(session, [entry.id for entry in entries])
    projects = [p for e in entries if (p := _project(e, e.content, due.get(e.id, {})))]
    totals = {"open": 0, "done": 0, "someday": 0}
    for project in projects:
        for key in totals:
            totals[key] += project["counts"][key]
    return {"projects": projects, "counts": totals, "more": more}


def _rewrite(session: Session, entry_id: int, change) -> tuple[Entry, dict]:  # noqa: ANN001
    """One line of one note changed and saved as an edit, under its save lock.
    Answers the note and its text before and after, which is the Undo's two
    bodies (`pushEntriesPutUndo`). A private note is not in the list, so it
    is not written from it either."""
    with one_save_at_a_time("entry", entry_id):
        entry = NOTES.writable(session, entry_id)
        if entry.is_private or entry.is_board:
            raise HTTPException(status_code=404, detail="That note could not be found.")
        before = manager_text.readable_content(entry)
        try:
            new = change(before)
        except LookupError as exc:
            raise HTTPException(status_code=409, detail="That task is no longer in the note. Reload to see it.") from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        try:
            editing.update(session, entry, EntryUpdate(content=new))
        except private_space.NeedsKey as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return entry, {"before": before, "content": new}


class _Line(BaseModel):
    line: int = Field(ge=0, le=200_000)
    text: str = Field(min_length=1, max_length=2000)


class TickIn(_Line):
    done: bool


class SomedayIn(_Line):
    someday: bool


class RenameIn(_Line):
    new_text: str = Field(min_length=1, max_length=task_lines.MAX_TASK)


class ToNoteIn(_Line):
    to_entry: int


class PriorityIn(_Line):
    priority: str = Field(pattern="^(high|low|normal)$")


class NotesIn(_Line):
    notes: str = Field(max_length=4000)


class MoveIn(_Line):
    target_line: int = Field(ge=0, le=200_000)
    target_text: str = Field(min_length=1, max_length=2000)
    after: bool = False


class AddIn(BaseModel):
    text: str = Field(min_length=1, max_length=task_lines.MAX_TASK)
    under_line: int | None = Field(default=None, ge=0, le=200_000)
    under_text: str | None = Field(default=None, max_length=2000)


def _named(session: Session, entry_id: int, words: str) -> list:
    """The note's open reminders whose words are this task's."""
    wanted = task_lines.shown(words).casefold()
    return [r for r in reminder_repo.open_on_notes(session, [entry_id]) if (r.text or "").strip().casefold() == wanted]


def _change(reminder, before: dict, after: dict) -> dict:  # noqa: ANN001
    """One reminder a task's write took with it, as the two bodies of its Undo."""
    return {"id": reminder.id, "before": before, "after": after}


@router.post("/{entry_id}/tick")
def tick(entry_id: int, body: TickIn, session: Session = Depends(get_session)) -> dict:
    entry, texts = _rewrite(session, entry_id, lambda text: task_lines.tick(text, body.line, body.text, body.done))
    moved = []
    if body.done:
        for reminder in _named(session, entry.id, body.text):
            if not reminder.recurring or reminder.recurring == "none":
                reminder_repo.complete(session, reminder, 0)
                moved.append(_change(reminder, {"done": False}, {"done": True}))
        session.commit()
    return {**_one(session, entry), **texts, "reminders": moved}


@router.post("/{entry_id}/someday")
def someday(entry_id: int, body: SomedayIn, session: Session = Depends(get_session)) -> dict:
    entry, texts = _rewrite(session, entry_id, lambda text: task_lines.park(text, body.line, body.text, body.someday))
    return {**_one(session, entry), **texts}


@router.post("/{entry_id}/add")
def add(entry_id: int, body: AddIn, session: Session = Depends(get_session)) -> dict:
    under = (body.under_line, body.under_text) if body.under_line is not None and body.under_text else None
    entry, texts = _rewrite(session, entry_id, lambda text: task_lines.add(text, body.text, under))
    return {**_one(session, entry), **texts}


@router.post("/{entry_id}/rename")
def rename(entry_id: int, body: RenameIn, session: Session = Depends(get_session)) -> dict:
    """The words change, and so do its reminder's, or the task would lose its due time."""
    entry, texts = _rewrite(session, entry_id, lambda text: task_lines.rename(text, body.line, body.text, body.new_text))
    moved = []
    if new := task_lines.shown(" ".join(body.new_text.split())):
        for reminder in _named(session, entry.id, body.text):
            moved.append(_change(reminder, {"text": reminder.text}, {"text": new}))
            reminder.text = new
        session.commit()
    return {**_one(session, entry), **texts, "reminders": moved}


@router.post("/{entry_id}/to-note")
def to_note(entry_id: int, body: ToNoteIn, session: Session = Depends(get_session)) -> dict:
    """The task, its notes, its sub-tasks, its marks and its reminders go to another note.
    The target is written first, so a refusal on either side loses nothing."""
    if body.to_entry == entry_id:
        raise HTTPException(status_code=422, detail="The task is already in that note.")
    source = NOTES.writable(session, entry_id)
    if source.is_private or source.is_board:
        raise HTTPException(status_code=404, detail="That note could not be found.")
    try:
        block = task_lines.block(manager_text.readable_content(source), body.line, body.text)
    except LookupError as exc:
        raise HTTPException(status_code=409, detail="That task is no longer in the note. Reload to see it.") from exc
    target, put = _rewrite(session, body.to_entry, lambda text: task_lines.add_block(text, block))
    entry, texts = _rewrite(session, entry_id, lambda text: task_lines.remove(text, body.line, body.text))
    moved = []
    for task in task_lines.flat(task_lines.parse("\n".join(block))):
        for reminder in _named(session, entry.id, task["text"]):
            moved.append(_change(reminder, {"entry_id": entry.id}, {"entry_id": target.id}))
            reminder.entry_id = target.id
            session.flush()
    session.commit()
    return {**_one(session, entry), **texts, "to": {"entry_id": target.id, **put}, "reminders": moved}


@router.post("/{entry_id}/priority")
def priority(entry_id: int, body: PriorityIn, session: Session = Depends(get_session)) -> dict:
    entry, texts = _rewrite(session, entry_id, lambda text: task_lines.prioritise(text, body.line, body.text, body.priority))
    return {**_one(session, entry), **texts}


@router.post("/{entry_id}/notes")
def notes(entry_id: int, body: NotesIn, session: Session = Depends(get_session)) -> dict:
    entry, texts = _rewrite(session, entry_id, lambda text: task_lines.annotate(text, body.line, body.text, body.notes))
    return {**_one(session, entry), **texts}


@router.post("/{entry_id}/move")
def move(entry_id: int, body: MoveIn, session: Session = Depends(get_session)) -> dict:
    entry, texts = _rewrite(session, entry_id, lambda text: task_lines.move(text, body.line, body.text, body.target_line, body.target_text, body.after))
    return {**_one(session, entry), **texts}


@router.post("/{entry_id}/delete")
def delete(entry_id: int, body: _Line, session: Session = Depends(get_session)) -> dict:
    """The task's line and its sub-tasks leave the note; the Undo puts the note back."""
    entry, texts = _rewrite(session, entry_id, lambda text: task_lines.remove(text, body.line, body.text))
    return {**_one(session, entry), **texts}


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
            wanted = (reminder.text or "").strip().casefold()
            same = [t for t in task_lines.flat(task_lines.parse(text)) if t["done"] != done and t["text"].casefold() == wanted]
            if len(same) != 1:
                return
            editing.update(session, entry, EntryUpdate(content=task_lines.tick(text, same[0]["line"], wanted, done)))
    except (HTTPException, LookupError, private_space.NeedsKey):
        return
