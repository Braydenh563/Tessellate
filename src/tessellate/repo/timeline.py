"""The queries the timeline feed is built from (L-world-class-820).

`api/routes_timeline.py` decides the window, the kinds and the page; these
are the statements. See `repo/__init__.py` for the rules every repository keeps.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import NamedTuple

from sqlalchemy import Select, String, and_, func, literal, or_, select, union_all
from sqlalchemy.orm import Session, aliased

from tessellate.core.database import LIKE_ESCAPE, Attachment, Entry, EntryDate, MediaUpload, Space, like_escape


def page_of(session: Session, statement: Select, column, id_column, limit: int) -> list:  # noqa: ANN001
    """The next `limit + 1` rows of a statement, newest first by `column` then id."""
    return list(session.scalars(statement.order_by(column.desc(), id_column.desc()).limit(limit + 1)))


def standing_page(session: Session, statement: Select, stands, limit: int) -> list[tuple]:  # noqa: ANN001
    """`page_of` for notes, each with the moment it stands at."""
    found = statement.add_columns(stands).order_by(stands.desc(), Entry.id.desc()).limit(limit + 1)
    return [(row[0], row[1]) for row in session.execute(found)]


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
        EntryDate.entry_id.in_(entry_ids), EntryDate.precision.not_in(LOOSE)
    )
    return {(row[0], row[1].date()) for row in session.execute(query)}


def space_names(session: Session) -> dict[str, str]:
    return {space.id: space.name for space in session.scalars(select(Space))}


def with_first_mention(query: Select):  # noqa: ANN201
    """`query` joined to each note's first mentioned date (its lowest-id row).

    Looked up in the join, so once for each note a statement reads, and the
    window, the density and the page read a plain column. Grouped over the
    whole notebook first, a page of 300 paid for every date there is.
    Returns (query, the alias).
    """
    mention, named = aliased(EntryDate), aliased(EntryDate)
    first = select(func.min(named.id)).where(named.entry_id == Entry.id).correlate(Entry).scalar_subquery()
    return query.select_from(Entry).outerjoin(mention, mention.id == first), mention


#: A phrase as loose as these is not a day: "next month" is no reason to stand on its first.
LOOSE = ("week", "month", "year")


def _day(column):  # noqa: ANN001, ANN202
    """A stored moment's day: dates are kept as naive text, so it is the first ten characters."""
    return func.substr(column, 1, 10, type_=String)


def with_later_days(query: Select, stands):  # noqa: ANN001, ANN201
    """`query` (one row a note) with a row for each day the note names besides `stands`, the moment it is placed at.

    A day named twice is its first mention's. Returns (query, the date's alias).
    """
    later, earlier = aliased(EntryDate), aliased(EntryDate)
    said_before = select(earlier.id).where(
        earlier.entry_id == later.entry_id, earlier.id < later.id,
        earlier.precision.not_in(LOOSE), _day(earlier.at) == _day(later.at),
    )
    joined = query.join(later, later.entry_id == Entry.id)
    return joined.where(later.precision.not_in(LOOSE), _day(later.at) != _day(stands), ~said_before.exists()), later


def later_days_page(session: Session, query: Select, later, mark: tuple | None, limit: int) -> list[tuple]:  # noqa: ANN001
    """The next `limit + 1` (note, date) rows of `with_later_days`, latest day first, past `mark` (at, date id)."""
    if mark is not None:
        query = query.where(or_(later.at < mark[0], and_(later.at == mark[0], later.id < mark[1])))
    found = session.execute(query.add_columns(later).order_by(later.at.desc(), later.id.desc()).limit(limit + 1))
    return [(row[0], row[1]) for row in found]


def names_a_date_between(since_wall: datetime | None, until_wall: datetime | None):  # noqa: ANN201
    """An EXISTS clause: the note names some date overlapping the window (decision 13).

    A span overlaps the window when it starts before the window ends and ends
    after it starts; a day's end is its own start.
    """
    named = [EntryDate.entry_id == Entry.id, EntryDate.precision.not_in(LOOSE)]
    named += [func.coalesce(EntryDate.until, EntryDate.at) >= since_wall] if since_wall is not None else []
    named += [EntryDate.at <= until_wall] if until_wall is not None else []
    return select(EntryDate.id).where(*named).correlate(Entry).exists()


def day_counts(session: Session, ranged: Select, stands, named: tuple | None) -> dict[str, int]:  # noqa: ANN001
    """Rows per day: the notes of `ranged` on the day each `stands`, and with `named` (the notes, a first and a last
    wall-clock moment) a row for each other day a note names. Counted in SQL (ARCH-11), in one statement.

    A note has one row on a day however it came to be there, so a named day counts its notes once each and a note's
    own day is left to that count when the note names it: no pairing of every date with the rest of its note's.
    """
    own = ranged.with_only_columns(_day(stands).label("day"), literal(1).label("rows")).order_by(None)
    if named is not None:
        notes, since_wall, until_wall = named
        date = aliased(EntryDate)
        own = own.where(
            ~select(date.id).where(date.entry_id == Entry.id, date.precision.not_in(LOOSE), _day(date.at) == _day(stands)).exists()
        )
        day = _day(EntryDate.at)
        dates = select(day.label("day"), func.count(EntryDate.entry_id.distinct()).label("rows")).where(
            EntryDate.precision.not_in(LOOSE), EntryDate.entry_id.in_(notes.with_only_columns(Entry.id))
        )
        dates = dates.where(EntryDate.at >= since_wall) if since_wall is not None else dates
        dates = dates.where(EntryDate.at <= until_wall) if until_wall is not None else dates
        days = union_all(own, dates.group_by(day)).subquery()
    else:
        days = own.subquery()
    rows = session.execute(select(days.c.day, func.sum(days.c.rows)).group_by(days.c.day)).all()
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
