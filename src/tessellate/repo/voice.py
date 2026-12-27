"""What the composer's voice may read, for the dashboard's line and the
companion's remarks (INBOX 743): notes that are not private, drafts, boards
or binned, as the plain dicts `composer_voice` takes (the reminders due are
`repo/reminders.due_by`).
Read only; see `repo/__init__.py` for the rules every repository keeps.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tessellate.core.config import loaded_users_clock
from tessellate.core.database import LIKE_ESCAPE, Category, Entry, like_escape
from tessellate.entry import manager

#: No private note, draft, board or bin.
SHOWN = (Entry.is_deleted == False, Entry.is_private == False, Entry.is_draft == False, Entry.is_board == False)  # noqa: E712

#: Written here, by the person: an import sets `source_path`, and Home said "You have written 1000 notes today" of one.
OWN = Entry.source_path == ""


def _starts(day: date) -> datetime:
    """The first moment of the person's `day`, as the naive UTC the columns hold: a UTC midnight put an evening's notes in tomorrow."""
    midnight = datetime.combine(day, datetime.min.time())
    return midnight - (loaded_users_clock(midnight + timedelta(hours=12)).utcoffset() or timedelta(0))


def as_notes(session: Session, rows: list[Entry]) -> list[dict]:
    """Notes as `composer_voice` reads them (id, content, day, tags, category)."""
    cats = {c.id: c.name for c in session.scalars(select(Category)).all()}
    return [
        {
            "id": e.id,
            "content": e.content or "",
            "created_at": loaded_users_clock(e.created_at).date().isoformat() if e.created_at else "",
            "tags": manager.shown_tags(e),
            "category": "" if cats.get(e.category_id, "").lower().startswith("uncategori") else cats.get(e.category_id, ""),
        }
        for e in rows
    ]


def recent(session: Session, limit: int = 120, *, own: bool = False) -> list[Entry]:
    return list(session.scalars(select(Entry).where(*SHOWN, *([OWN] if own else [])).order_by(Entry.created_at.desc()).limit(limit)).all())


def this_day_before(session: Session, today: date, limit: int = 10) -> list[Entry]:
    """Notes written on today's month and day in an earlier year."""
    shift = f"{(datetime.combine(today, datetime.min.time()) - _starts(today)).total_seconds():+.0f} seconds"
    return list(session.scalars(
        select(Entry)
        .where(*SHOWN, Entry.created_at < _starts(date(today.year, 1, 1)), func.strftime("%m-%d", Entry.created_at, shift) == today.strftime("%m-%d"))
        .order_by(Entry.created_at.desc())
        .limit(limit)
    ).all())


def written_on(session: Session, today: date, asked: list[str], *, own: bool = True) -> dict[date, int]:
    """How many shown notes were written (not `own`: brought in) on each of the `asked` days (today and yesterday), counted in SQL.

    A created-at range a day, which `ix_entries_created_order` serves: `date()`
    of every note's column was a SCAN of the table at 5,000 notes (L-world-class-125).
    """
    counts = {day: session.scalar(select(func.count()).select_from(Entry).where(*_window(day, 1), OWN if own else ~OWN)) or 0 for day in map(date.fromisoformat, asked)}
    return {day: n for day, n in counts.items() if n}
def stale_plans(session: Session, before: date, limit: int = 20) -> list[Entry]:
    """Notes written before `before` that still hold an unticked checklist
    item, oldest first (the companion's drift remark, CHAT_PLAN P5)."""
    return list(session.scalars(
        select(Entry)
        .where(*SHOWN, Entry.created_at < datetime.combine(before, datetime.min.time()), Entry.content.like("%- [ ]%"))
        .order_by(Entry.created_at)
        .limit(limit)
    ).all())


def by_ids(session: Session, ids: list[int]) -> list[Entry]:
    """The shown notes among `ids` (a private or binned one is left out)."""
    if not ids:
        return []
    return list(session.scalars(select(Entry).where(*SHOWN, Entry.id.in_(ids))).all())


def _window(today: date, days: int) -> tuple:
    """Shown notes written in the `days` up to and including today (`composer_voice._this_week`'s days)."""
    return (*SHOWN, Entry.created_at >= _starts(today - timedelta(days=days - 1)), Entry.created_at < _starts(today + timedelta(days=1)))


def week_counts(session: Session, today: date, days: int) -> tuple[int, dict[str, int]]:
    """How many shown notes were written in the window, and how many under each named category, in SQL
    (L-chat-312: the remark read the newest 120 and said "121 notes this week" with 642 written)."""
    window = (*_window(today, days), OWN)
    total = session.scalar(select(func.count()).select_from(Entry).where(*window)) or 0
    rows = session.execute(select(Category.name, func.count()).select_from(Entry).join(Category, Category.id == Entry.category_id).where(*window).group_by(Category.name)).all()
    return total, {name: n for name, n in rows if name and not name.lower().startswith("uncategori")}


def written_with(session: Session, today: date, days: int, *, word: str = "", tag: str = "") -> int:
    """How many shown notes in the window hold `word` (any case) or are filed under `tag`, in SQL."""
    held = Entry.content.ilike(f"%{like_escape(word)}%", escape=LIKE_ESCAPE) if word else Entry.tags.like(f'%"{like_escape(tag)}"%', escape=LIKE_ESCAPE)
    return session.scalar(select(func.count()).select_from(Entry).where(*_window(today, days), held)) or 0
