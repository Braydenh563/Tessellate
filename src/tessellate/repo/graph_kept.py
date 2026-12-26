"""Goals, reminders, bookmarks and recordings as nodes on the Graph (L-general-5406): the second half of what
`entry/by_address.py` reads for one thing's Referenced by list, for every thing of a kind at once.

Only what is joined to something on the map is given: a bookmark on its own says nothing about the notes, and a
library of a thousand would bury them. A private or binned thing, and a private note's tie to one, are left out."""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core.database import (
    Bookmark,
    DocumentBookmark,
    EntryBookmark,
    Goal,
    GoalItem,
    GoalLink,
    GoalNote,
    Recording,
    Reminder,
)
from tessellate.entry import by_address, media_names
from tessellate.repo import documents as documents_repo
from tessellate.repo import goal_links
from tessellate.repo import references as references_repo

KINDS = {"goal": Goal, "reminder": Reminder, "bookmark": Bookmark, "recording": Recording}
_NAME = re.compile(r"\[\[\s*([^\[\]|\n]+?)\s*(?=\||\]\])")

End = tuple[str, int]


def _end(kind: str, row_id: int) -> End:
    """A board and a map are entries, drawn under their note's number."""
    return ("note" if kind in goal_links.ENTRY_KINDS else kind, row_id)


def _stored(session: Session) -> Iterator[tuple[End, End]]:
    """The ties kept in a table of their own or a column."""
    for left, right, columns in (
        ("goal", "note", (GoalNote.goal_id, GoalNote.entry_id)),
        ("goal", "reminder", (GoalItem.goal_id, GoalItem.reminder_id)),
        ("bookmark", "note", (EntryBookmark.bookmark_id, EntryBookmark.entry_id)),
        ("bookmark", "document", (DocumentBookmark.bookmark_id, DocumentBookmark.document_id)),
        ("reminder", "note", (Reminder.id, Reminder.entry_id)),
        ("reminder", "document", (Reminder.id, Reminder.document_id)),
        ("recording", "note", (Recording.id, Recording.entry_id)),
    ):
        for one, other in session.execute(select(*columns).where(columns[1].is_not(None))):
            yield (left, one), (right, other)
    for goal_id, kind, ref_id in session.execute(select(GoalLink.goal_id, GoalLink.kind, GoalLink.ref_id)):
        yield ("goal", goal_id), _end(kind, ref_id)


def _written(session: Session, kind: str) -> Iterator[tuple[End, End]]:
    """The ties a text holds by the thing's address, `[the plan](#/notes/goals/3)`."""
    like = by_address.pattern_for(kind, ())
    for row, text in by_address._written(session, like):
        for row_id in by_address.ids_in(kind, text):
            yield (kind, row_id), _end(row["kind"], row["id"])
    for reminder in references_repo.reminders_holding(session, like):
        for row_id in by_address.ids_in(kind, f"{reminder.text}\n{reminder.description or ''}"):
            yield (kind, row_id), ("reminder", reminder.id)


def _titled(session: Session) -> Iterator[tuple[End, End]]:
    """The recordings a `[[title]]` or `![[title]]` opens. Only one whose title is written somewhere is looked for."""
    texts = [*references_repo.entries_holding(session, "%[[%"), *documents_repo.writing(session, "%[[%")]
    said = {name.lower() for row in texts for name in _NAME.findall(row.content or "")}
    if not said:
        return
    for recording in session.scalars(select(Recording).where(Recording.deleted_at.is_(None))):
        if media_names.name_of(recording).lower() in said:
            notes, documents = media_names.showing(session, recording)
            yield from ((("recording", recording.id), ("note", note.id)) for note in notes)
            yield from ((("recording", recording.id), ("document", document.id)) for document in documents)


def _of_kind(ends: set[End], kind: str) -> list[int]:
    return [row_id for name, row_id in ends if name == kind]


def _pairs(session: Session, wanted: list[str]) -> list[tuple[End, End]]:
    """Every tie of a thing of these kinds, a tie said two ways twice."""
    pairs = list(_stored(session)) if wanted else []
    for kind in wanted:
        pairs += _written(session, kind)
    if "recording" in wanted:
        pairs += _titled(session)
    return pairs


def _things(session: Session, names: dict[str, dict[int, str]], kept: set[End]) -> list[dict]:
    """The rows of `kept`, each kind in the order it was made."""
    things = []
    for kind, titles in names.items():
        model = KINDS[kind]
        ids = _of_kind(kept, kind)
        for row_id, made in session.execute(select(model.id, model.created_at).where(model.id.in_(ids)).order_by(model.id)):
            things.append({"kind": kind, "id": row_id, "title": titles[row_id], "created_at": made})
    return things


def joined(session: Session, kinds: Iterable[str], drawn: set[End], limit: int) -> tuple[list[dict], list[tuple[End, End]]]:
    """(the things of these kinds with a tie to something drawn or to each other, `{kind, id, title, created_at}`; the
    ties, each once). `drawn` is what the map has already: `("note", 4)`, `("document", 2)`. The newest `limit` of a kind."""
    wanted = [kind for kind in KINDS if kind in set(kinds)]
    pairs = _pairs(session, wanted)
    ends = {end for pair in pairs for end in pair}
    names = {kind: goal_links.named(session, kind, _of_kind(ends, kind)) for kind in wanted}
    there = drawn | {(kind, row_id) for kind, titles in names.items() for row_id in sorted(titles, reverse=True)[:limit]}
    ties = {tuple(sorted(pair)): pair for pair in pairs if pair[0] != pair[1] and there.issuperset(pair)}
    kept = {end for pair in ties.values() for end in pair} - drawn
    return _things(session, names, kept), list(ties.values())
