"""Names typed with a slip, read through the speller (L-chat-381).

"notes tagged japn", "the Helth category", "the harbour roadmap board", "move
them to the Wrok space": a name the notebook does not hold exactly is folded
onto the one it nearly equals, when exactly one does. The app's own
`spelling.distance` is the measure, so a slip means here what it means in the
composer. A tie or a far miss folds
nothing: the exact name goes through and finds nothing, which is honest.
"""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai import spelling
from tessellate.entry import manager


def _fold_key(text: str) -> str:
    return " ".join(str(text).lower().replace("-", " ").replace("_", " ").split())


def _reach(wanted: str) -> float:
    """How far a name may sit from the typed one: a slip or two, never a different word."""
    return 0.75 if len(wanted) < 5 else 1.1 if len(wanted) < 8 else 1.6


def fold(wanted: str, names: Iterable[str]) -> str | None:
    """The one name `wanted` means: exact (case aside), then the single nearest within reach, else None."""
    pool = [n for n in dict.fromkeys(names) if n]
    key = _fold_key(wanted)
    if not key:
        return None
    for name in pool:
        if _fold_key(name) == key:
            return name
    scored = sorted((spelling.distance(key, _fold_key(n)), n) for n in pool)
    if not scored or scored[0][0] > _reach(key):
        return None
    if len(scored) > 1 and scored[1][0] - scored[0][0] < 0.3:
        return None
    return scored[0][1]


def tag(session: Session, wanted: str) -> str:
    """`wanted` as the notebook spells that tag; unchanged when none is near."""
    from tessellate.core.database import Entry

    names: dict[str, None] = {}
    for (raw,) in session.execute(select(Entry.tags).where(Entry.is_deleted.is_(False))):
        for t in manager.tags_from_json(raw):
            names[t] = None
    return fold(wanted, names) or wanted


def category(session: Session, wanted: str) -> str:
    """`wanted` as the notebook spells that category; unchanged when none is near."""
    from tessellate.core.database import Category

    return fold(wanted, session.scalars(select(Category.name))) or wanted


def space(session: Session, wanted: str) -> str:
    """`wanted` as the notebook spells that space (by name or id); unchanged when none is near (L-chat-405)."""
    from tessellate.core.database import Space

    rows = session.execute(select(Space.id, Space.name)).all()
    return fold(wanted, [r.name for r in rows]) or fold(wanted, [r.id for r in rows]) or wanted
