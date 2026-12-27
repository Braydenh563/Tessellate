"""Everything a goal or one of its steps points to (L-general-5404): the one door for a link of any kind.

A note, a board and a map are entries, whose links `goal_notes` keeps; the rest are rows of `goal_links`. A list names
only what is neither private nor in the bin, so a goal card never shows a private title."""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import delete as sa_delete
from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core.database import (
    Attachment, Bookmark, Contact, Document, Entry, Goal, GoalItem, GoalLink, GoalNote, MediaUpload, Recording, Reminder,
)
from tessellate.entry import private_space
from tessellate.entry.manager_purge import board_type_of
from tessellate.repo import Invalid, NotFound, goal_notes
from tessellate.search.index_store import ENTRY_KINDS

THINGS = {
    "document": Document, "bookmark": Bookmark, "recording": Recording, "reminder": Reminder,
    "contact": Contact, "goal": Goal, "file": Attachment, "image": MediaUpload,
}
KINDS = (*ENTRY_KINDS, *THINGS)
_UNNAMED = {"document": "Untitled document", "recording": "Recording", "bookmark": "Bookmark"}


def _title(kind: str, row) -> str:  # noqa: ANN001
    from tessellate.entry.manager_text import strip_inline_markdown, wiki_plain

    if kind == "reminder":
        return strip_inline_markdown(wiki_plain(row.text))
    words = {"bookmark": ("title", "url"), "contact": ("name",), "file": ("filename",), "image": ("original_name",)}.get(kind, ("title",))
    return next((said for word in words if (said := getattr(row, word))), "") or _UNNAMED.get(kind, "Untitled")


def named(session: Session, kind: str, ids: Iterable[int] | None = None) -> dict[int, str]:
    """`{id: title}` for the things of a kind that a list may name: these, or every one."""
    model = THINGS[kind]
    rows = list(session.scalars(select(model) if ids is None else select(model).where(model.id.in_(set(ids)))))
    #: A file, a recording or a reminder of a note is as private, and as binned, as its note.
    owners = {row.entry_id for row in rows if getattr(row, "entry_id", None)}
    shown = set(session.scalars(select(Entry.id).where(Entry.id.in_(owners), Entry.is_private.is_(False), Entry.deleted_at.is_(None)))) if owners else set()
    private = private_space.private_space_ids(session)
    return {
        row.id: _title(kind, row) for row in rows
        if getattr(row, "deleted_at", None) is None
        and not any(getattr(row, mark, False) for mark in ("is_private", "in_private_note", "board_only"))
        and getattr(row, "workspace_id", None) not in private
        and (not getattr(row, "entry_id", None) or row.entry_id in shown)
    }


def _same(goal_id: int, kind: str, ref_id: int, item_id: int | None):  # noqa: ANN202
    return (GoalLink.goal_id == goal_id, GoalLink.kind == kind, GoalLink.ref_id == ref_id, GoalLink.item_id.is_(None) if item_id is None else GoalLink.item_id == item_id)


def link(session: Session, goal_id: int, kind: str, ref_id: int, item_id: int | None = None) -> bool:
    """Whether it is a new link; one that is there stays as it is. A private or missing thing is refused."""
    if kind in ENTRY_KINDS:
        note = session.get(Entry, ref_id)
        if note is None or note.is_private or note.is_deleted:
            raise NotFound("That note could not be found.")
        return goal_notes.link(session, goal_id, ref_id, item_id) is not None
    if ref_id not in named(session, kind, [ref_id]):
        raise NotFound(f"That {kind} could not be found.")
    if kind == "goal" and ref_id == goal_id:
        raise Invalid("A goal cannot link to itself.")
    return _put(session, goal_id, kind, ref_id, item_id)


def held(session: Session, goal_id: int, kind: str, ref_id: int, item_id: int | None = None) -> bool:
    """Whether that goal or step links to it."""
    if kind in ENTRY_KINDS:
        return any(note["id"] == ref_id and note["item_id"] == item_id for note in goal_notes.notes_of(session, goal_id))
    return session.scalar(select(GoalLink.id).where(*_same(goal_id, kind, ref_id, item_id))) is not None


def _put(session: Session, goal_id: int, kind: str, ref_id: int, item_id: int | None) -> bool:
    if held(session, goal_id, kind, ref_id, item_id):
        return False
    session.add(GoalLink(goal_id=goal_id, kind=kind, ref_id=ref_id, item_id=item_id))
    session.flush()
    return True


def unlink(session: Session, goal_id: int, kind: str, ref_id: int, item_id: int | None = None) -> bool:
    """Whether a link was there to take off."""
    if kind in ENTRY_KINDS:
        return goal_notes.unlink(session, goal_id, ref_id, item_id)
    return bool(session.execute(sa_delete(GoalLink).where(*_same(goal_id, kind, ref_id, item_id))).rowcount)


def links_of(session: Session, goal_id: int) -> list[dict]:
    """Every link by its ids, a private or binned thing's too: what a deleted goal's Undo puts back."""
    rows = session.execute(select(GoalLink.item_id, GoalLink.kind, GoalLink.ref_id).where(GoalLink.goal_id == goal_id).order_by(GoalLink.id))
    return goal_notes.links_of(session, goal_id) + [{"item_id": item_id, "kind": kind, "ref_id": ref_id} for item_id, kind, ref_id in rows]


def relink(session: Session, goal_id: int, links: list[dict], item_ids: dict) -> None:
    """`links_of`'s answer onto a restored goal (`goal_notes.relink`). A thing that is gone for good is skipped."""
    from tessellate.entry.bin import including_binned

    goal_notes.relink(session, goal_id, [row for row in links if row.get("entry_id")], item_ids)
    for row in links:
        model, old = THINGS.get(row.get("kind") or ""), row.get("item_id")
        if model is None or (old is not None and old not in item_ids):
            continue
        with including_binned(session):
            there = session.get(model, row.get("ref_id") or 0) is not None
        if there:
            _put(session, goal_id, row["kind"], row["ref_id"], item_ids.get(old))


def move(session: Session, kind: str, old: int, new: int) -> list[tuple[int, int | None, bool]]:
    """One thing was joined into another: what pointed to it points to the one kept. Each place as `(goal, step, the one
    kept was there already)`, which `move_back` takes."""
    rows = session.execute(select(GoalLink.goal_id, GoalLink.item_id).where(GoalLink.kind == kind, GoalLink.ref_id == old)).all()
    places = [(goal_id, item_id, not _put(session, goal_id, kind, new, item_id)) for goal_id, item_id in rows]
    session.execute(sa_delete(GoalLink).where(GoalLink.kind == kind, GoalLink.ref_id == old))
    return places


def move_back(session: Session, kind: str, places: list[tuple[int, int | None, bool]], old: int, new: int) -> None:
    """A place whose link was taken off since the join, or that is gone, stays as it is."""
    for goal_id, item_id, both in places:
        if held(session, goal_id, kind, new, item_id):
            _put(session, goal_id, kind, old, item_id)
            if not both:
                unlink(session, goal_id, kind, new, item_id)


def drop_goal(session: Session, goal_id: int) -> None:
    goal_notes.drop_goal(session, goal_id)
    session.execute(sa_delete(GoalLink).where(GoalLink.goal_id == goal_id))


def drop_item(session: Session, goal_id: int, item_id: int) -> None:
    goal_notes.drop_item(session, goal_id, item_id)
    session.execute(sa_delete(GoalLink).where(GoalLink.goal_id == goal_id, GoalLink.item_id == item_id))


def by_goal(session: Session, goal_ids: list[int], notes: dict[int, list[dict]]) -> dict[int, list[dict]]:
    """Per goal, `{kind, id, title, item_id}` for all it and its steps point to, oldest link first of each sort.
    `notes` is `goal_notes.by_goal`'s answer, which the caller has already."""
    noted = {note["id"] for rows in notes.values() for note in rows}
    boards = {board.id: board_type_of(board) for board in session.scalars(select(Entry).where(Entry.id.in_(noted), Entry.is_board.is_(True)))} if noted else {}
    found = {goal_id: [{"kind": boards.get(note["id"], "note"), **note} for note in rows] for goal_id, rows in notes.items()}
    rows = list(session.scalars(select(GoalLink).where(GoalLink.goal_id.in_(goal_ids)).order_by(GoalLink.id))) if goal_ids else []
    names = {kind: named(session, kind, [row.ref_id for row in rows if row.kind == kind]) for kind in {row.kind for row in rows}}
    for row in rows:
        if row.ref_id in names[row.kind]:
            found.setdefault(row.goal_id, []).append({"kind": row.kind, "id": row.ref_id, "title": names[row.kind][row.ref_id], "item_id": row.item_id})
    return found


def pointing_at(session: Session, kind: str, ids: Iterable[int]) -> dict[int, list[tuple[Goal, str]]]:
    """Per thing, the goals that link to it, newest first, each once, with the words of the step the link is on ("" for
    the goal itself)."""
    wanted = set(ids)
    if not wanted:
        return {}
    table, ref = (GoalNote, GoalNote.entry_id) if kind in ENTRY_KINDS else (GoalLink, GoalLink.ref_id)
    query = (
        select(ref, Goal, GoalItem.text).join(Goal, Goal.id == table.goal_id).outerjoin(GoalItem, GoalItem.id == table.item_id)
        .where(ref.in_(wanted), *([] if kind in ENTRY_KINDS else [GoalLink.kind == kind])).order_by(Goal.id.desc(), table.id)
    )
    found: dict[int, dict[int, tuple[Goal, str]]] = {}
    for ref_id, goal, step in session.execute(query):
        found.setdefault(ref_id, {}).setdefault(goal.id, (goal, step or ""))
    return {ref_id: list(goals.values()) for ref_id, goals in found.items()}
