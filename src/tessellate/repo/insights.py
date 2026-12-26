"""The note reads behind the dashboard stats, heatmap, digests and anniversaries (L-world-class-820).

`api/routes_insights.py` shapes these into numbers and sentences. See
`repo/__init__.py` for the rules every repository keeps.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import Integer, cast, func, select
from sqlalchemy.orm import Session, aliased

from tessellate.core.database import Category, Entry, EntryLink


def _notes():  # noqa: ANN202
    """Notes only: not binned, not a draft, not a board (the one count the app shows)."""
    return (Entry.is_deleted == False, Entry.is_draft == False, Entry.is_board == False)  # noqa: E712


def total_and_oldest(session: Session):  # noqa: ANN201
    """(the note count, the oldest note's day) in one statement (L-world-class-352)."""
    return session.execute(select(func.count(Entry.id), func.min(Entry.created_at)).where(*_notes())).one()


def created_since(session: Session, since: datetime) -> list[datetime]:
    """Only the day is read, so only the column is (a note loaded whole was 204 ms on 5,000)."""
    return list(session.scalars(select(Entry.created_at).where(*_notes(), Entry.created_at >= since)))


#: How much of a note is read to name it: its heading or first line, never the whole text.
NAME_CHARS = 600


def sky(session: Session, categories: int, each: int) -> list:
    """(id, category, the note's opening, its length, created_at) of the newest `each` notes in each of the
    `categories` biggest categories: the constellation's stars. Never a private note, whose words stay sealed.
    Equals go by name, as `categories.note_counts` lists them: the two are drawn as one sky."""
    biggest = (
        select(Entry.category_id)
        .join(Category, Category.id == Entry.category_id)
        .where(*_notes())
        .group_by(Entry.category_id)
        .order_by(func.count(Entry.id).desc(), Category.name)
        .limit(categories)
        .subquery()
    )
    place = func.row_number().over(partition_by=Entry.category_id, order_by=(Entry.created_at.desc(), Entry.id.desc()))
    ranked = (
        select(Entry.id, place.label("place"))
        .where(*_notes(), Entry.is_private == False, Entry.category_id.in_(select(biggest.c.category_id)))  # noqa: E712
        .subquery()
    )
    return list(
        session.execute(
            select(
                Entry.id,
                Category.name.label("category"),
                func.substr(Entry.content, 1, NAME_CHARS).label("opening"),
                func.length(Entry.content).label("length"),
                Entry.created_at,
            )
            .join(ranked, ranked.c.id == Entry.id)
            .join(Category, Category.id == Entry.category_id)
            .where(ranked.c.place <= each)
            .order_by(ranked.c.place)
        )
    )


#: `sky_made` counts notes by this much time, in seconds: every time zone is a whole number of them from UTC, so a day
#: is that day wherever the notebook is read.
SKY_MADE_SECONDS = 900


def sky_made(session: Session) -> dict[str, list[list[int]]]:
    """When each category's notes were written: `[quarter of an hour since 1970, how many]`, the oldest first.
    The constellation draws the newest of a big category, so its past days are counted from this."""
    quarter = (cast(func.strftime("%s", Entry.created_at), Integer) // SKY_MADE_SECONDS).label("quarter")
    rows = session.execute(
        select(Category.name, quarter, func.count(Entry.id))
        .join(Category, Category.id == Entry.category_id)
        .where(*_notes())
        .group_by(Category.name, quarter)
        .order_by(Category.name, quarter)
    )
    said: dict[str, list[list[int]]] = {}
    for name, at, count in rows:
        said.setdefault(name, []).append([at, count])
    return said


def sky_between(session: Session) -> list[tuple[str, str, int]]:
    """`(category, category, how many links join their notes)` for each two that share any, by name. Every link counts,
    not only those of the notes drawn, so the card and its larger view place the categories alike. As the stars do, it
    leaves out private notes."""
    one, other = aliased(Entry), aliased(Entry)
    near, far = aliased(Category), aliased(Category)
    kept = [
        rule
        for note in (one, other)
        for rule in (note.is_deleted == False, note.is_draft == False, note.is_board == False, note.is_private == False)  # noqa: E712
    ]
    rows = session.execute(
        select(near.name, far.name, func.count(EntryLink.id))
        .join(one, one.id == EntryLink.source_entry_id)
        .join(other, other.id == EntryLink.target_entry_id)
        .join(near, near.id == one.category_id)
        .join(far, far.id == other.category_id)
        .where(near.id != far.id, *kept)
        .group_by(near.name, far.name)
    )
    shared: dict[tuple[str, str], int] = {}
    for a, b, count in rows:
        pair = (min(a, b), max(a, b))
        shared[pair] = shared.get(pair, 0) + count
    return [(a, b, count) for (a, b), count in sorted(shared.items())]


def sky_links(session: Session, ids: list[int]) -> dict[int, list[int]]:
    """Each of these notes' links to another of them, by id, once however many links join the two."""
    linked: dict[int, set[int]] = {}
    pairs = select(EntryLink.source_entry_id, EntryLink.target_entry_id).where(
        EntryLink.source_entry_id.in_(ids), EntryLink.target_entry_id.in_(ids)
    )
    for a, b in session.execute(pairs):
        if a != b:
            linked.setdefault(a, set()).add(b)
            linked.setdefault(b, set()).add(a)
    return {note: sorted(others) for note, others in linked.items()}


def on_this_day(session: Session, now: datetime, limit: int = 5) -> list[Entry]:
    """Notes written on today's day of the month, at least 28 days ago; never a private one."""
    return list(
        session.scalars(
            select(Entry)
            .where(
                Entry.is_deleted == False,  # noqa: E712
                Entry.is_private == False,  # noqa: E712
                Entry.created_at <= now - timedelta(days=28),
                func.strftime("%d", Entry.created_at) == f"{now.day:02d}",
            )
            .order_by(Entry.id)
            .limit(limit)
        )
    )


def shared_since(session: Session, cutoff: datetime, limit: int | None = None) -> list[Entry]:
    """Non-private notes written since `cutoff`, oldest first (they go to the AI)."""
    query = select(Entry).where(
        Entry.is_deleted == False,  # noqa: E712
        Entry.is_private == False,  # noqa: E712
        Entry.created_at >= cutoff,
    )
    if limit:
        query = query.order_by(Entry.created_at).limit(limit)
    return list(session.scalars(query))
