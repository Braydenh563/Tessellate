"""The queries the timeline feed is built from (L-world-class-820).

`api/routes_timeline.py` decides the window, the kinds and the page; these
are the statements. See `repo/__init__.py` for the rules every repository keeps.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import NamedTuple

from sqlalchemy import Select, String, func, or_, select
from sqlalchemy.orm import Session, aliased

from tessellate.core.database import LIKE_ESCAPE, Attachment, Entry, EntryDate, MediaUpload, Space, like_escape


def page_of(session: Session, statement: Select, column, id_column, limit: int) -> list:  # noqa: ANN001
    """The next `limit + 1` rows of a statement, newest first by `column` then id."""
    return list(session.scalars(statement.order_by(column.desc(), id_column.desc()).limit(limit + 1)))


def visible_notes() -> Select:
    """Notes and boards that are not binned; private text stays out of a view."""
    return select(Entry).where(
        Entry.is_deleted == False,  # noqa: E712
        Entry.is_private == False,  # noqa: E712
    )


def dates_of(session: Session, entry_ids: list[int]) -> list[EntryDate]:
    """Every date the notes mention, lowest id first. One query rather than one per note."""
    return list(session.scalars(select(EntryDate).where(EntryDate.entry_id.in_(entry_ids)).order_by(EntryDate.id)))


def _own_plans() -> tuple:
    """A page saved from the web, a draft, a board, an archived or a private note is not where your plans are read from."""
    return (*visible_notes().whereclause.clauses, Entry.is_draft.is_(False), Entry.is_board.is_(False), Entry.archived_at.is_(None),
            Entry.source_url.is_(None))


def plans_saying(session: Session, words: tuple[str, ...], since: datetime) -> list[Entry]:
    """Your own notes touched since `since` that hold any of these words, newest first."""
    held = or_(*(Entry.content.ilike(f"%{like_escape(word)}%", escape=LIKE_ESCAPE) for word in words))
    return list(session.scalars(select(Entry).where(*_own_plans(), held, func.coalesce(Entry.edited_at, Entry.created_at) >= since)
                                .order_by(Entry.id.desc())))


class NamedDay(NamedTuple):
    """A day a note names, by its phrase."""

    phrase: str
    at: datetime
    until: datetime | None
    precision: str


class Naming(NamedTuple):
    """The note that names it."""

    id: int
    content: str


def dates_from(session: Session, since_wall: datetime) -> list[tuple[NamedDay, Naming]]:
    """Every day a note of your own names on or after `since_wall`, soonest first: a week or a year is too loose to be
    a day."""
    query = (
        select(EntryDate.phrase, EntryDate.at, EntryDate.until, EntryDate.precision, Entry.id, Entry.content)
        .join(Entry, Entry.id == EntryDate.entry_id)
        .where(
            EntryDate.at >= since_wall,
            EntryDate.precision.not_in(("week", "year")),
            *_own_plans(),
        )
        .order_by(EntryDate.at, EntryDate.id)
    )
    return [(NamedDay(*row[:4]), Naming(*row[4:])) for row in session.execute(query)]


def days_named(session: Session, entry_ids: list[int]) -> set[tuple[int, date]]:
    """(note, day) for every single day these notes name, past ones too."""
    query = select(EntryDate.entry_id, EntryDate.at).where(
        EntryDate.entry_id.in_(entry_ids), EntryDate.precision.not_in(("week", "month", "year"))
    )
    return {(row[0], row[1].date()) for row in session.execute(query)}


def space_names(session: Session) -> dict[str, str]:
    return {space.id: space.name for space in session.scalars(select(Space))}


def with_first_mention(query: Select):  # noqa: ANN201
    """`query` joined to each note's first mentioned date (its lowest-id row).

    Found once for the whole notebook as a grouped subquery and joined, so the
    window, the density and the page read a plain column. As correlated
    subqueries they ran per note for every use. Returns (query, the alias).
    """
    first_pick = (
        select(EntryDate.entry_id.label("entry_id"), func.min(EntryDate.id).label("pick"))
        .group_by(EntryDate.entry_id)
        .subquery("first_mention")
    )
    mention = aliased(EntryDate)
    joined = query.outerjoin(first_pick, first_pick.c.entry_id == Entry.id).outerjoin(mention, mention.id == first_pick.c.pick)
    return joined, mention


def names_a_date_between(since_wall: datetime | None, until_wall: datetime | None):  # noqa: ANN201
    """An EXISTS clause: the note names some date overlapping the window (decision 13).

    A span overlaps the window when it starts before the window ends and ends
    after it starts; a day's end is its own start.
    """
    named = [EntryDate.entry_id == Entry.id]
    named += [func.coalesce(EntryDate.until, EntryDate.at) >= since_wall] if since_wall is not None else []
    named += [EntryDate.at <= until_wall] if until_wall is not None else []
    return select(EntryDate.id).where(*named).correlate(Entry).exists()


def day_counts(session: Session, ranged: Select, mention_at) -> dict[str, int]:  # noqa: ANN001
    """Notes per day, counted in SQL (ARCH-11). Dates are stored as naive UTC text, so the day is its first ten characters."""
    day = func.substr(func.coalesce(mention_at, Entry.created_at), 1, 10, type_=String)
    rows = session.execute(
        ranged.with_only_columns(day.label("day"), func.count()).select_from(Entry).order_by(None).group_by("day")
    ).all()
    return {str(when): int(count) for when, count in rows if when}


def photo_rows(session: Session) -> tuple[list, list]:
    """The shown pictures with an EXIF date: uploads not kept off the Library, and files of notes neither binned nor private."""
    shown = list(session.query(MediaUpload).filter(MediaUpload.date_taken.isnot(None), MediaUpload.board_only.is_(False)))
    files = session.execute(
        select(Attachment).join(Entry, Attachment.entry_id == Entry.id).where(
            Attachment.date_taken.isnot(None), Entry.is_deleted == False, Entry.is_private == False  # noqa: E712
        )
    ).scalars()
    return shown, list(files)
