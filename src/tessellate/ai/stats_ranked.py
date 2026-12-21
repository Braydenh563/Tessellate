"""The rows and lead sentence of a ranked count (L-chat-717), split from notebook_stats so that file stays under its cap."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tessellate.core.database import Category, Entry


def _ns():
    from tessellate.ai import notebook_stats  # lazy: notebook_stats imports this module

    return notebook_stats


def ranked(session: Session, by: str, counts: list[tuple[str, int]], total: int) -> list[dict]:
    """The rows a ranked count draws as cards (L-chat-717): each name with its count, its share of the notebook, the
    date of its newest note and that note's id and the next few, newest first, so a card opens its notes and the
    records column shows the leader's. `by` is "category" or "tag"."""
    if by == "category":
        found = session.execute(_ns()._visible(select(Category.name, Entry.id, Entry.created_at).join(Category, Category.id == Entry.category_id)).order_by(Entry.created_at.desc(), Entry.id.desc())).all()
        held = [(name, note, made) for name, note, made in found]
    else:
        held = [(tag, note, made) for note, raw, made in session.execute(_ns()._visible(select(Entry.id, Entry.tags, Entry.created_at)).order_by(Entry.created_at.desc(), Entry.id.desc())).all() for tag in set(_ns()._tags_of(raw))]
    rows = []
    for name, n in counts:
        mine = [(note, made) for label, note, made in held if label == name]
        rows.append({"label": name, "count": n, "share": round(n / total, 3) if total else 0.0,
                     "newest": mine[0][1].date().isoformat() if mine and mine[0][1] else "", "ids": [note for note, _ in mine[:5]]})
    return rows


def leads(names: list[str], n: int, total: int, noun: str) -> str:
    """"Courses & Study leads with 11 of 46 notes." (or "A and B lead with 11 of 46 notes each.")."""
    of = f"{n} of {total} notes" if total else _ns()._plural(n, "note")
    if len(names) == 1:
        return f"{names[0]} leads with {of}."
    return f"{' and '.join([', '.join(names[:-1]), names[-1]] if len(names) > 2 else names)} lead with {of} each."


def total_notes(session: Session) -> int:
    return int(session.scalar(_ns()._visible(select(func.count(Entry.id)))) or 0)
