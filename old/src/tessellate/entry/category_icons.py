"""Which icon each category wears, and the keeping of it.

Two columns on `Category`. `icon` is the person's: an icon, or `DOT` for "the
colour dot, please", and it always wins. `auto_icon` is the app's own choice
(`ai/category_icons.py`), made once and kept, so an icon never changes by
itself; a rename asks again, since the words it came from are gone. The
setting `category_icons_auto` hides the app's choices without forgetting them.
"""

from __future__ import annotations

import logging

from sqlalchemy import select, update
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from tessellate.ai import category_icons
from tessellate.core import deps
from tessellate.core.database import Category
from tessellate.core.emoji import icon_or_none
from tessellate.entry.manager import UNCATEGORISED
from tessellate.repo import categories as categories_repo

#: In `icon`: the person asked for the colour dot. Never an icon's own shape
#: (`core/emoji.icon_or_none` refuses it), so the two cannot be confused.
DOT = "dot"
#: In `auto_icon`: the name and the notes were read and nothing fits; and the
#: same once the search model has looked too. NULL is "not settled yet".
READ, NOTHING = "", "-"
#: A category with fewer notes than this may still become clear, so its notes
#: are read again next time.
SETTLED_NOTES = 8
#: How much of a category is read: its newest notes, the head of each.
NOTES_READ, NOTE_CHARS = 40, 600


def automatic_on() -> bool:
    return bool(deps.get_config().get_preference("category_icons_auto", True))


def _chosen(category: Category) -> str | None:
    """The app's own choice for this category, or None."""
    return category.auto_icon if category.auto_icon not in (None, READ, NOTHING) else None


def worn(category: Category, automatic: bool) -> dict:
    """`icon` is what every surface draws in place of the dot (None: the dot),
    `icon_by` whose it is: "you", "auto", or None when nobody chose."""
    if category.icon:
        return {"icon": None if category.icon == DOT else category.icon, "icon_by": "you"}
    auto = _chosen(category) if automatic else None
    return {"icon": auto, "icon_by": "auto" if auto else None}


def _notes(session: Session, category: Category) -> list[str]:
    return categories_repo.newest_texts(session, category.id, NOTES_READ, NOTE_CHARS)


def _taken(rows: list[Category]) -> dict[str, set[str]]:
    """The icons in use, per space: two spaces are two sets of categories."""
    taken: dict[str, set[str]] = {}
    for row in rows:
        taken.setdefault(row.workspace_id, set()).add(row.icon or _chosen(row) or "")
    return taken


def _read(session: Session, category: Category, taken: set[str]) -> str | None:
    """What the words settle: an icon, `READ` when nothing fits, or None while
    there is too little to go on."""
    icon = category_icons.first_free(category_icons.from_name(category.name), taken)
    if icon:
        return icon
    notes = _notes(session, category)
    icon = category_icons.first_free(category_icons.from_notes(notes), taken)
    return icon or (READ if len(notes) >= SETTLED_NOTES else None)


def _keep(session: Session, found: dict[int, str]) -> None:
    """Written past the ORM's flush hooks: a mark is not an edit of anything."""
    if not found:
        return
    try:
        for category_id, icon in found.items():
            session.execute(update(Category).where(Category.id == category_id).values(auto_icon=icon))
        session.commit()
    except OperationalError:
        #: Another writer holds the database; the next listing asks again.
        session.rollback()


def _settle(session: Session, waiting: tuple, read, rows: list[Category] | None = None) -> int:  # noqa: ANN001
    """`read(category, taken)` for each category in one of the `waiting`
    states, oldest first, so the same notebook always settles the same way."""
    rows = sorted(rows if rows is not None else session.scalars(select(Category)), key=lambda row: row.id)
    open_rows = [r for r in rows if r.auto_icon in waiting and not r.icon and r.name != UNCATEGORISED]
    if not open_rows:
        return 0
    taken, found = _taken(rows), {}
    for row in open_rows:
        icon = read(row, taken[row.workspace_id])
        if icon is not None and icon != row.auto_icon:
            found[row.id] = icon
            taken[row.workspace_id].add(icon)
    _keep(session, found)
    return len(found)


def settle(session: Session, rows: list[Category] | None = None) -> int:
    """Choose for every category that has no icon yet, from its words.
    `rows` is every category, when the caller holds them already."""
    if not automatic_on():
        return 0
    return _settle(session, (None,), lambda row, taken: _read(session, row, taken), rows)


def settle_by_meaning(session: Session, service) -> int:  # noqa: ANN001
    """Choose for the ones the words did not settle, by the search model.
    Off the request path (the notes' own backfill): it embeds a phrase a group."""
    if not automatic_on() or not service.is_ready():
        return 0
    phrases: list = []

    def read(row: Category, taken: set[str]) -> str | None:
        if not phrases:
            phrases.extend(service.embed_many(category_icons.group_phrases()))
        name = service.embed_text(row.name)
        if name is None or any(vector is None for vector in phrases):
            return None
        scores = (float(name @ vector) for vector in phrases)
        nothing = NOTHING if row.auto_icon == READ else None
        return category_icons.first_free(category_icons.nearest(scores), taken) or nothing

    return _settle(session, (None, READ), read)


def backfill(service, session_factory) -> None:  # noqa: ANN001
    """`settle_by_meaning` as the backfill's last step; never its failure."""
    session = session_factory()
    try:
        settle_by_meaning(session, service)
    except Exception:  # noqa: BLE001
        logging.getLogger("tessellate.categories").warning("category icons were not chosen by meaning", exc_info=True)
    finally:
        session.close()


def options(session: Session, name: str, category: Category | None) -> dict:
    """What the look sheet offers a category (None: one being made) called
    `name`: `automatic`, what it wears when nobody chooses, and `fits`, every
    icon with a reason to be its own, the ones no other category wears first."""
    others = select(Category)
    if category is not None:
        others = others.where(Category.workspace_id == category.workspace_id, Category.id != category.id)
    taken = set().union(*_taken(list(session.scalars(others))).values())
    fits = category_icons.candidates(name, _notes(session, category) if category else [])
    kept = _chosen(category) if category and category.name == name else None
    automatic = kept or category_icons.first_free(category_icons.from_name(name), taken)
    return {"automatic": automatic if automatic_on() else None, "fits": sorted(fits, key=lambda icon: icon in taken)}


def bring_in(category: Category, row: dict) -> None:
    """An imported category's icons, where this notebook has not chosen: the
    person's own, and the app's, so a moved notebook looks the same."""
    icon, auto = row.get("icon"), row.get("auto_icon")
    if not category.icon and isinstance(icon, str):
        category.icon = DOT if icon == DOT else icon_or_none(icon)
    if category.auto_icon is None and isinstance(auto, str):
        category.auto_icon = icon_or_none(auto)
