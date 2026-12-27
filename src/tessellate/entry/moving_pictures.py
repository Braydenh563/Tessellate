"""Pictures that go with what shows them, and how any row is put in a space.

Under both `moving` (notes) and `moving_things` (everything else), which each bring the pictures only the moved things show.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core import media_gc
from tessellate.core.database import Category, Goal, MediaUpload, impersonate_workspace
from tessellate.entry import manager, private_space


def home(row) -> str:  # noqa: ANN001
    return row.workspace_id or ("" if isinstance(row, Goal) else "default")  # a goal may be in no space


def pictures_of(session: Session, holders: set[tuple[str, int]]) -> list[MediaUpload]:
    """The uploads only these (`("document", 3)`, `("note", 8)`) show. One something else uses too stays where it is."""
    used, _ = media_gc.usage_map(session)
    names = [name for name, uses in used.items() if uses and all((u["kind"], u["id"]) in holders for u in uses)]
    return list(session.scalars(select(MediaUpload).where(MediaUpload.filename.in_(names)))) if names else []


def category_names(session: Session, rows: list) -> dict[int, str]:
    ids = {row.category_id for row in rows if getattr(row, "category_id", None) is not None}
    if not ids:
        return {}
    with impersonate_workspace(session, "all"):
        return dict(session.execute(select(Category.id, Category.name).where(Category.id.in_(ids))).all())


def put(session: Session, rows: list, space_id: str | None) -> None:
    """The rows in the space; a category goes by its name, made there when the space has none of it."""
    names = category_names(session, rows)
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
        shown = pictures_of(session, {(kind, note) for kind in ("note", "board") for note in note_ids})
        rows = [row for row in shown if row.workspace_id not in shut and home(row) != space_id and not row.in_private_note]
        put(session, rows, space_id)
