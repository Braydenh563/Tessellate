"""Still open: every loose end in one list (L-general-8507).

`GET /still-open` reads what the notes and the reminders already hold and keeps nothing of its own: the unticked tasks
(`entry/task_lines.py`), the open promises (`ai/promises.py`), the questions no note has answered (`ai/questions.py`) and
the reminders whose time has gone. Each row says which it is, the words it came from and the note they stand in, and is
ticked, put off and dismissed over that kind's own routes.

**Put off is a reminder** on the row's note under the row's own words (`remind_as`), which is what gives a task its time
already. While its time is ahead the row waits in `later`; once it has gone the row is back, late, and the reminder is
not a second row beside it.
"""

from __future__ import annotations

from collections import Counter
from datetime import date, datetime, tzinfo
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from tessellate.ai import promises, questions, warm_reads
from tessellate.ai.study import note_title
from tessellate.api import routes_note_tasks
from tessellate.core import afterunlock, clock, config, text_memo
from tessellate.core.database import Entry
from tessellate.core.deps import get_session
from tessellate.entry import task_lines
from tessellate.repo import notes as notes_repo
from tessellate.repo import reminders as reminder_repo

router = APIRouter(prefix="/still-open", tags=["still-open"])

#: Yours to do, waiting on somebody, not answered yet; and what has been put off to a day still ahead.
GROUPS = ("mine", "theirs", "asked", "later")
KINDS = ("task", "promise", "question", "reminder")
#: More notes with a box, or more open questions, than anybody has: the list says "every", so neither is cut short.
MOST = 10_000
#: The longest words a reminder takes (`ReminderCreate.text`).
REMINDER_TEXT_MAX = 500
#: What `_open_in` read of each note; emptied by a lock with every other such memory (`core/text_memo.py`).
_TASKS = text_memo.Rows(4_000)


def _row(kind: str, group: str, entry_id: int | None, what: str, at: datetime | None, **more: object) -> dict:
    return {"kind": kind, "group": group, "entry_id": entry_id, "what": what, "remind_as": what[:REMINDER_TEXT_MAX], "at": at, "due": None, **more}


def _promises(session: Session) -> tuple[list[dict], dict[tuple[int, int], dict]]:
    """The open promises, and the row of each tick box one of them is: a promise written as a task is one loose end."""
    book = promises.ledger(session)
    rows, boxes = [], {}
    for promise in book.of("open"):
        said, name = promise.said[-1], book.names(promise.owing)
        mine = promise.side == promises.MINE
        what = promise.what
        remind_as = f"{what} ({name})" if mine else f"Ask {name}: {what[:1].lower()}{what[1:]}"
        rows.append(_row(
            "promise", "mine" if mine else "theirs", said.entry_id, what, promise.said[0].at,
            id=promise.id, person=name, quote=said.line.quote, note_title=book.title(said.entry_id), due=promise.due,
            side="mine" if mine else "theirs", box=None,
        ) | {"remind_as": remind_as[:REMINDER_TEXT_MAX]})
        boxes |= {(s.entry_id, s.line.at): rows[-1] for s in promise.said if s.line.box is not None}
    return rows, boxes


def _open_in(entry: Entry, zone: tzinfo | None) -> tuple[dict, ...]:
    """The unticked tasks of one note, from memory while its words and its day are the same."""
    key = (entry.id, entry.content, entry.tags, entry.created_at, str(zone))
    kept = _TASKS.get(key)
    if kept is not None:
        return kept
    project = routes_note_tasks._project(entry, entry.content, {})
    tasks = task_lines.flat(project["tasks"]) if project and not project["someday"] else []
    return _TASKS.put(key, tuple(
        _row(
            "task", "mine", entry.id, task["text"], clock.aware_utc(entry.created_at),
            id=f"{entry.id}-{task['line']}", line=task["line"], note_title=project["title"],
            due=date.fromisoformat(task["due_day"]) if task.get("due_day") else None,
        )
        for task in tasks
        if not task["done"] and not task["someday"] and task["text"].strip()
    ))


def read_ahead(session: Session, turns: afterunlock.Turns) -> None:
    """The tasks and the questions read once after an unlock (`warm_reads`): the first look waited for both."""
    zone = config.loaded_user_now().tzinfo
    for entry in notes_repo.with_task_boxes(session, MOST):
        _open_in(entry, zone)
        turns.rest()
    questions.listing(session, state="open", limit=MOST)


warm_reads.READERS.append(read_ahead)


def _tasks(session: Session, boxes: dict[tuple[int, int], dict], zone: tzinfo | None) -> list[dict]:
    """The tasks that are no promise's box. One that is gives its promise the line it stands on (`box`), so the promise
    set aside parks the task too and does not come back as one."""
    rows = []
    for entry in notes_repo.with_task_boxes(session, MOST):
        for task in _open_in(entry, zone):
            promise = boxes.get((task["entry_id"], task["line"]))
            if promise is None:
                rows.append(dict(task))
            else:
                promise["box"] = {"entry_id": task["entry_id"], "line": task["line"], "what": task["what"]}
    return rows


def _questions(session: Session) -> list[dict]:
    items = questions.listing(session, state="open", limit=MOST)["items"]
    away = notes_repo.archived_among(session, {item["entry_id"] for item in items})
    return [
        _row(
            "question", "asked", item["entry_id"], item["display"] or item["text"],
            clock.aware_utc(datetime.fromisoformat(item["asked_at"])) if item["asked_at"] else None,
            id=item["id"], quote=item["text"], note_title=item["note_title"],
        )
        for item in items
        if item["entry_id"] not in away
    ]


def _reminder(reminder: reminder_repo.Reminder, note: Entry | None) -> dict:
    """A late reminder that is nobody else's row."""
    title = note_title(note.content, size=60) if note is not None and not note.is_deleted else ""
    return _row("reminder", "mine", reminder.entry_id, reminder.text, clock.aware_utc(reminder.due_at), id=reminder.id, note_title=title)


def _ends(reminder: reminder_repo.Reminder) -> datetime:
    return clock.aware_utc(reminder.end_at or reminder.due_at)


def _with_reminder(row: dict, reminder: reminder_repo.Reminder, now: datetime) -> None:
    """The time a reminder gives a row: late once it has gone, in `later` while it is ahead."""
    row |= {"reminder_id": reminder.id, "due_at": clock.aware_utc(reminder.due_at).isoformat(), "late": _ends(reminder) < now}
    if not row["late"]:
        row["group"] = "later"


def _order(row: dict, zone: tzinfo | None) -> tuple:
    """Late first and the longest late first of those, then what has a day, then the newest written."""
    when = datetime.fromisoformat(row["due_at"]).astimezone(zone).date() if row.get("due_at") else row["due"]
    written = -row["at"].timestamp() if row["at"] else 0.0
    return (when is None, when.toordinal() if when else 0, written)


def collect(session: Session) -> list[dict]:
    """Every loose end, each in its group and in the order to look at them."""
    now = config.loaded_user_now()
    every = reminder_repo.every(session)
    notes = {note.id: note for note in notes_repo.by_ids(session, {r.entry_id for r in every if r.entry_id})}
    #: A reminder about a private note stands in no list but Reminders, open vault or not, as its note does.
    waiting = [r for r in every if not (r.entry_id in notes and notes[r.entry_id].is_private)]
    named: dict[tuple[int | None, str], reminder_repo.Reminder] = {}
    for reminder in waiting:
        named.setdefault((reminder.entry_id, (reminder.text or "").strip().casefold()), reminder)
    rows, boxes = _promises(session)
    tasks = _tasks(session, boxes, now.tzinfo)
    #: A promise whose box is no open task was parked for someday in Tasks: it waits there, not here.
    parked = {id(row) for row in boxes.values() if row["box"] is None}
    rows = [row for row in rows if id(row) not in parked] + tasks
    rows += _questions(session)
    return sorted(_joined(rows, waiting, named, notes, now), key=lambda row: _order(row, now.tzinfo))


def _joined(rows: list[dict], waiting: list[reminder_repo.Reminder], named: dict, notes: dict[int, Entry], now: datetime) -> list[dict]:
    """The rows with the reminder each one has, then the late reminders that are nobody's."""
    taken = set()
    for row in rows:
        row["late"] = row["due"] is not None and row["due"] < now.date()
        box = row.get("box") or {}
        #: A promise written as a task may have the reminder made for the task, under the task's words.
        reminder = named.get((row["entry_id"], row["remind_as"].strip().casefold())) or named.get(
            (box.get("entry_id"), box.get("what", "").strip().casefold())
        )
        if reminder is not None:
            _with_reminder(row, reminder, now)
            taken.add(reminder.id)
    for reminder in waiting:
        if reminder.id not in taken and _ends(reminder) < now:
            row = _reminder(reminder, notes.get(reminder.entry_id))
            _with_reminder(row, reminder, now)
            rows.append(row)
    return rows


@router.get("")
def still_open(
    kind: Literal["task", "promise", "question", "reminder"] | None = None,
    limit: int = Query(default=50, ge=1, le=500),
    session: Session = Depends(get_session),
) -> dict:
    """`{groups, totals, kinds, late}`: the first `limit` rows of each group, of one kind when `kind` says so; how many
    each group holds; and, over the whole list, how many there are of each kind and how many are late."""
    rows = collect(session)
    shown = [row for row in rows if kind is None or row["kind"] == kind]
    totals = Counter(row["group"] for row in shown)
    kinds = Counter(row["kind"] for row in rows if row["group"] != "later")
    return {
        "groups": {name: [row for row in shown if row["group"] == name][:limit] for name in GROUPS},
        "totals": {name: totals[name] for name in GROUPS},
        "kinds": {name: kinds[name] for name in KINDS},
        "late": sum(row["late"] for row in rows),
    }
