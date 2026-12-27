"""Moving everything that is not a note into another space (L-general-4617).

`moving.to_space` moves notes and what hangs off them. This is the same act for a
document, a picture or file, a recording, a saved link, a reminder, a contact
and a chat: one map of kinds, one move, one answer for Undo. What a thing takes
with it is in `_with_it`; how it is sealed or opened at a private space's door is
`private_space`'s, the code that seals a whole space.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core import backup_tidy, media_gc
from tessellate.core.database import (
    Attachment, Bookmark, Category, Contact, Conversation, Document, Goal, GoalItem, MediaUpload, Recording, Reminder, Space, impersonate_workspace,
)
from tessellate.entry import manager, manager_private, moving, points_kept, private_space

KINDS = {
    "document": Document, "media": MediaUpload, "attachment": Attachment, "recording": Recording,
    "bookmark": Bookmark, "reminder": Reminder, "contact": Contact, "chat": Conversation, "goal": Goal,
}


def _of_a_goal(session: Session, ids: list[int]) -> set[int]:
    """The reminders of these that are a step of a goal in a space. Such a reminder says the step's words, so it goes
    where its goal goes and never alone. Off the tables themselves: a locked goal still holds its own."""
    goals, steps = Goal.__table__, GoalItem.__table__
    asked = select(steps.c.reminder_id).join(goals, goals.c.id == steps.c.goal_id)
    return set(session.connection().execute(asked.where(goals.c.workspace_id.is_not(None), steps.c.reminder_id.in_(ids))).scalars())


def _seen(session: Session, kind: str, ids: list[int]) -> list:
    """The rows of these ids the request can see, less those a note, a document or a goal holds: its file or reminder goes where it goes."""
    model = KINDS[kind]
    rows = list(session.scalars(select(model).where(model.id.in_(list(dict.fromkeys(ids))))))
    if kind == "reminder":
        stepped = _of_a_goal(session, [row.id for row in rows])
        return [row for row in rows if row.entry_id is None and row.document_id is None and row.id not in stepped]
    return [row for row in rows if kind != "attachment" or row.entry_id is None]


def _pages_under(session: Session, documents: list[Document]) -> list[Document]:
    """The pages kept under these documents, however deep, that are in the same space as the page above them."""
    found, above = [], {d.id: d.workspace_id for d in documents}
    known = set(above)
    while above:
        rows = session.scalars(select(Document).where(Document.parent_id.in_(above), Document.id.not_in(known))).all()
        rows = [row for row in rows if row.workspace_id == above[row.parent_id]]
        found += rows
        above = {row.id: row.workspace_id for row in rows}
        known |= set(above)
    return found


def _pictures_of(session: Session, holders: set[tuple[str, int]]) -> list[MediaUpload]:
    """The uploads only these (`("document", 3)`, `("note", 8)`) show. One something else uses too stays where it is."""
    used, _ = media_gc.usage_map(session)
    names = [name for name, uses in used.items() if uses and all((u["kind"], u["id"]) in holders for u in uses)]
    return list(session.scalars(select(MediaUpload).where(MediaUpload.filename.in_(names)))) if names else []


def _with_it(session: Session, kind: str, rows: list) -> list:
    """The rows and what goes with them: a document's pages, its own pictures and its reminders."""
    if kind == "goal" and rows:  # a step's reminder is the step's words: it goes where its goal goes
        steps = select(GoalItem.reminder_id).where(GoalItem.goal_id.in_([g.id for g in rows]))
        with impersonate_workspace(session, "all"):
            return [*rows, *session.scalars(select(Reminder).where(Reminder.id.in_(steps)))]
    if kind != "document" or not rows:
        return rows
    with impersonate_workspace(session, "all"):
        documents = rows + _pages_under(session, rows)
        due = session.scalars(select(Reminder).where(Reminder.document_id.in_([d.id for d in documents])))
        return [*documents, *_pictures_of(session, {("document", d.id) for d in documents}), *due]


def _names(session: Session, rows: list) -> dict[int, str]:
    ids = {row.category_id for row in rows if getattr(row, "category_id", None) is not None}
    if not ids:
        return {}
    with impersonate_workspace(session, "all"):
        return dict(session.execute(select(Category.id, Category.name).where(Category.id.in_(ids))).all())


def _put(session: Session, rows: list, space_id: str | None) -> None:
    """The rows in the space; a category goes by its name, made there when the space has none of it."""
    names = _names(session, rows)
    with impersonate_workspace(session, space_id or ""):
        for row in rows:
            name = names.get(getattr(row, "category_id", None))
            if name:
                row.category_id = manager.get_or_create_category(session, name, space_id).id
            #: Only a goal can be in no space: what goes with it goes to the default one.
            row.workspace_id = space_id or (None if isinstance(row, Goal) else "default")
        session.flush()


def bring_pictures(session: Session, note_ids: list[int], space_id: str) -> None:
    """The pictures only these notes and boards show go with them, as a document's do: left behind, each sat in the old
    space's Files as one nothing uses. At a private space's door a picture is the note's own to seal (`private_files`)."""
    shut = private_space.private_space_ids(session)
    if space_id in shut:
        return
    with impersonate_workspace(session, "all"):
        shown = _pictures_of(session, {(kind, note) for kind in ("note", "board") for note in note_ids})
        rows = [row for row in shown if row.workspace_id not in shut and _home(row) != space_id and not row.in_private_note]
        _put(session, rows, space_id)


def _through_the_door(session: Session, rows: list, left_private: set[int], into_private: bool, keep_private: bool) -> None:
    """Sealed on the way into a private space, and opened on the way out of one. A file, a link or a chat has no privacy
    of its own, so out of a private space it is an ordinary one; a document or a contact stays private when asked."""
    owned = [row for row in rows if not isinstance(row, Document)]
    if into_private:
        private_space.seal_rows(session, owned)  # a document is sealed by the commit hook that seals whatever joins the space
        return
    leaving = [row for row in rows if id(row) in left_private]
    for row in leaving:
        if isinstance(row, Document):
            private_space.leave_private_space(session, row, keep_private=keep_private)
        elif isinstance(row, (Contact, Goal)) and keep_private:
            row.is_private = True
    session.flush()
    private_space.unseal_rows(session, [row for row in leaving if not isinstance(row, Document)])


def _home(row) -> str:  # noqa: ANN001
    return row.workspace_id or ("" if isinstance(row, Goal) else "default")  # a goal may be in no space


def _where_they_were(rows: list) -> dict[str, dict[str, str]]:
    """`{kind: {id: space}}`, which is what Undo sends back."""
    kinds = {model: name for name, model in KINDS.items()}
    before: dict[str, dict[str, str]] = {}
    for row in rows:
        before.setdefault(kinds[type(row)], {})[str(row.id)] = _home(row)
    return before


def to_space(session: Session, space_id: str | None, kind: str, ids: list[int], *, keep_private: bool = True) -> dict:
    """Move these into one space, or (goals only, `space_id` None) out of every space. Answers `{"moved": n, "from": {kind: {id: old space}}, "held": n}`: `from` names
    everything that went, which is what Undo sends back, and `held` how many stayed because a note, a document or a goal holds them."""
    if space_id is not None and session.get(Space, space_id) is None:
        raise LookupError("That space could not be found.")
    seen = _seen(session, kind, ids)
    asked = [row for row in seen if _home(row) != (space_id or "")]
    held = len(set(ids)) - len(seen)
    if not asked:
        return {"moved": 0, "from": {}, "held": held}
    rows = [row for row in _with_it(session, kind, asked) if _home(row) != (space_id or "")]
    before = _where_they_were(rows)
    said = f"{len(asked)} {kind}(s) to " + (f"the space {space_id}" if space_id else "no space")
    _move(session, rows, space_id, said, keep_private)
    return {"moved": len(asked), "from": before, "held": held}


def _move(session: Session, rows: list, space_id: str | None, said: str, keep_private: bool) -> None:
    """The rows into the space, through its door: sealed or opened as it asks."""
    private = private_space.private_space_ids(session)
    left_private = {id(row) for row in rows if row.workspace_id in private}
    into = space_id in private
    people = [row for row in rows if isinstance(row, Contact)]
    with impersonate_workspace(session, ""):
        points = [(row, points_kept.going(session, row, into)) for row in people]
    _put(session, rows, space_id)
    if into:
        backup_tidy.owe_scrub(session.connection())
    with impersonate_workspace(session, ""):
        _through_the_door(session, rows, left_private, into, keep_private)
        moving.log_placed(session, said, document=[r.id for r in rows if isinstance(r, Document)])
        session.commit()
        for row, notes in points:
            points_kept.gone_to(session, row, notes, space_id)
        session.commit()
    if into:  # what was readable a moment ago leaves no copy in the file's free pages or its log
        manager_private.scrub_private_leftovers(session)
