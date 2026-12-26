"""What points at a thing by its address in the app, `[the plan](#/notes/goals/3)` or a map node's link (L-general-3332).

The app's one picker writes that address for whatever a `[[name]]` cannot say (pick-things.js), and "Copy app link" copies
it with the page's own address in front, so only the hash is matched. One scan for every kind: a note, a document, a
board or map and a reminder are read; a private or binned one never is."""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable

from sqlalchemy.orm import Session

from tessellate.core.database import Entry, Goal, Recording, Reminder
from tessellate.entry import media_names
from tessellate.entry.manager_purge import board_type_of
from tessellate.entry.manager_text import plain_label, strip_inline_markdown, wiki_plain
from tessellate.repo import documents as documents_repo
from tessellate.repo import goal_links
from tessellate.repo import references as references_repo

#: The words before the number, as router.js `ROUTE_OBJECTS` writes them.
PATHS = {
    "note": "notes", "document": "docs", "recording": "library/recording", "reminder": "reminders",
    "goal": "notes/goals", "bookmark": "library/links", "contact": "library/contacts",
}
#: Rows a list shows.
MOST = 60
#: A markdown link round the address, whole, for the sentence it sits in to mark.
_LINK = r"(?:\[[^\[\]\n]*\]\(<?[^\s()<>]*)?"


def _pattern(kind: str) -> re.Pattern[str]:
    return re.compile(rf"#/{PATHS[kind]}/(\d+)(?!\d)")


def ids_in(kind: str, text: str | None) -> set[int]:
    """The things of a kind whose address a text holds."""
    return {int(match[1]) for match in _pattern(kind).finditer(text or "")}


def pattern_for(kind: str, wanted: Collection[int]) -> str:
    """The LIKE that narrows a scan to texts holding one of these addresses; `ids_in` decides."""
    return f"%#/{PATHS[kind]}/{next(iter(wanted)) if len(wanted) == 1 else ''}%"


def spans(kind: str, row_id: int, text: str) -> list[tuple[int, int]]:
    """Where a text links to this thing by its address."""
    found = re.finditer(rf"{_LINK}#/{PATHS[kind]}/{int(row_id)}(?!\d)(?:[^\s()<>]*>?\))?", text or "")
    return [match.span() for match in found]


def _day(when) -> str | None:  # noqa: ANN001
    return when.isoformat() if when else None


def note_row(note: Entry) -> dict:
    return {"kind": "note", "id": note.id, "title": plain_label(note.content, 60) or "Untitled note", "at": _day(note.created_at)}


def document_row(document) -> dict:  # noqa: ANN001
    return {"kind": "document", "id": document.id, "title": document.title or "Untitled document", "at": _day(document.updated_at)}


def board_row(board: Entry) -> dict:
    kind = board_type_of(board)
    return {"kind": kind, "id": board.id, "title": plain_label(board.content, 60) or f"Untitled {kind}", "at": _day(board.created_at)}


def reminder_row(reminder: Reminder) -> dict:
    words = strip_inline_markdown(wiki_plain(reminder.text))
    return {"kind": "reminder", "id": reminder.id, "title": words, "at": _day(reminder.due_at), "done": bool(reminder.done)}


def goal_row(goal: Goal) -> dict:
    return {"kind": "goal", "id": goal.id, "title": strip_inline_markdown(wiki_plain(goal.title)), "at": None}


def _written(session: Session, like: str) -> Iterable[tuple[dict, str]]:
    """(a row, its text) for every note, document, board and map matching the pattern, newest first of each."""
    for note in reversed(references_repo.entries_holding(session, like)):
        yield (board_row(note) if note.is_board else note_row(note)), note.content
    for document in reversed(documents_repo.writing(session, like)):
        yield document_row(document), document.content
    for board, data in references_repo.objects_holding(session, like):
        yield board_row(board), data


def holders(session: Session, kind: str, wanted: Collection[int]) -> dict[int, list[dict]]:
    """Per wanted id, the notes, documents, boards and maps that hold its address: `{kind, id, title, at}`, each once."""
    found: dict[int, dict[tuple[str, int], dict]] = {row_id: {} for row_id in wanted}
    if not wanted:
        return {}
    for row, text in _written(session, pattern_for(kind, wanted)):
        key = (row["kind"], row["id"])
        for row_id in ids_in(kind, text) & found.keys():
            if key != (kind, row_id):
                found[row_id].setdefault(key, row)
    return {row_id: list(rows.values()) for row_id, rows in found.items()}


def added(session: Session, kind: str, row_id: int, rows: list[dict]) -> list[dict]:
    """`rows` with everything that holds this thing's address or is a goal linked to it, each thing once: its first row stands."""
    more = holders(session, kind, {row_id})[row_id]
    more += [
        reminder_row(reminder)
        for reminder in references_repo.reminders_holding(session, pattern_for(kind, {row_id}))
        if (kind, row_id) != ("reminder", reminder.id)
        and row_id in ids_in(kind, f"{reminder.text}\n{reminder.description or ''}")
    ]
    more += [goal_row(goal) for goal, _ in goal_links.pointing_at(session, kind, [row_id]).get(row_id, [])]
    have = {(row["kind"], row["id"]) for row in rows}
    return (rows + [row for row in more if (row["kind"], row["id"]) not in have])[:MOST]


def _own(session: Session, kind: str, item: Goal | Reminder | Recording) -> list[dict]:
    """What points at it another way: a recording's note and the `[[title]]`s, the goals a reminder is a step of."""
    if kind == "reminder":
        return [goal_row(goal) for goal in references_repo.goals_with_step(session, item.id)]
    if kind != "recording":
        return []
    note = session.get(Entry, item.entry_id) if item.entry_id else None
    rows = [note_row(note)] if note is not None and not note.is_deleted and not note.is_private else []
    notes, documents = media_names.showing(session, item)
    rows += [row for row in map(note_row, reversed(notes)) if row not in rows]
    return rows + [document_row(document) for document in reversed(documents)]


def pointing_at(session: Session, kind: str, item: Goal | Reminder | Recording) -> list[dict]:
    """Everything in the notebook that points at a goal, a reminder or a recording."""
    return added(session, kind, item.id, _own(session, kind, item))
