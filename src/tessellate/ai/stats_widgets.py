"""The figures the dashboard's widgets show, from the Statistics page's own builders (owner, 2026-12-26: "is this in
it?" of the Writing pace card, which it was not).

A widget names the keys it draws and the stretch of days they are of, and is sent what the page says for that key and
those days, made by the same function (`stats_page.sections`). So a widget cannot count a thing its own way, and one
that shows a figure the page lacks has nothing to read. Every widget is in exactly one of the two tables below: the
test reads the names from the app's own list (`DASH_WIDGETS` in dashboard.js, `tests/test_stats_widgets_1226.py`)."""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from tessellate.ai import stats_book, stats_page, stats_period
from tessellate.ai.stats_period import ALL, Period
from tessellate.ai.stats_phrase import Desk
from tessellate.ai.stats_sheet import HEAT_DAYS, Sheet

#: The stretches a widget is of: two weeks, a year of whole weeks, and everything.
FORTNIGHT, YEAR, WHOLE = "fortnight", "year", ALL
#: Names a widget can use: the tag cloud's 60. A page's ranking is the first of the same row.
MOST = 60

WIDGETS: dict[str, tuple[tuple[str, str], ...]] = {
    "stats": ((FORTNIGHT, "notes-day"), (WHOLE, "categories")),
    "streak": ((WHOLE, "run_now"), (WHOLE, "run")),
    "pace": ((FORTNIGHT, "words"), (FORTNIGHT, "words_day"), (FORTNIGHT, "best_day"), (FORTNIGHT, "words-day")),
    "heatmap": ((YEAR, "notes"), (YEAR, "busiest"), (YEAR, "notes-days")),
    "categories": ((WHOLE, "categories"), (WHOLE, "to_check")),
    "mix": ((WHOLE, "categories"),),
    "top-tags": ((WHOLE, "tags"),),
    "tag-cloud": ((WHOLE, "tags"),),
    "most-linked": ((WHOLE, "most_linked"),),
    "orphans": ((WHOLE, "notes"), (WHOLE, "loose"), (WHOLE, "connected"), (WHOLE, "loose_oldest")),
    "unfinished": ((WHOLE, "unfinished"),),
    "goals": ((WHOLE, "goals_open"),),
    "cards": ((WHOLE, "cards_due"), (WHOLE, "cards")),
    "review": ((WHOLE, "to_check"),),
}

#: The widgets with no figure of their own, each with why, and the page's keys that say how many where there are any.
ROWS: dict[str, tuple[str, tuple[str, ...]]] = {
    "week": ("the page's own headline for this week, from `/statistics`", ("notes", "words")),
    "today": ("today's reminders and dated tasks, to tick", ("reminders_today", "reminders_overdue")),
    "reminders": ("the next reminders, to tick", ("reminders_open",)),
    "still-open": ("what is not finished, promised or answered yet, to tick or open", ("tasks_open", "reminders_overdue")),
    "most-used": ("notes to open, private ones too while the vault is open", ("used",)),
    "most-opened": ("notes to open, private ones too while the vault is open", ("opened",)),
    "focus": ("a timer kept in this browser: the page's own line reads the same function", ()),
    "recent-notes": ("notes to open", ()),
    "pinned": ("notes to open", ()),
    "on-this-day": ("notes to open", ()),
    "random": ("a note to open", ()),
    "boards": ("boards to open", ("boards", "maps")),
    "documents": ("documents to open", ("documents",)),
    "bookmarks": ("pages to open", ()),
    "questions": ("questions to ask again", ("chats",)),
    "digest": ("a summary in words", ()),
    "activity": ("what happened, as a list", ()),
    "night": ("what was done overnight, as a list", ()),
    "tensions": ("a button", ()),
    "capture": ("a field to write in", ()),
    "backups": ("the state of the backups, not of what was written", ()),
    "art": ("a picture", ()),
    "clock": ("a tool", ()),
    "stopwatch": ("a tool", ()),
    "alarm": ("a tool", ()),
    "convert": ("a tool", ()),
    "calculator": ("a tool", ()),
}


def span(name: str, now: datetime) -> Period:
    today = now.date()
    if name == WHOLE:
        return stats_period.named(ALL, today)
    return Period(today - timedelta(days=(14 if name == FORTNIGHT else HEAT_DAYS) - 1), today)


def _marks(sheet: Sheet) -> dict[str, dict]:
    """Every figure, chart and list of a sheet, by its key."""
    held = {one["key"]: one for one in stats_page.headline(sheet)}
    for part in stats_page.sections(sheet):
        held |= {one["key"]: one for kind in ("figures", "charts", "lists") for one in part[kind]}
    return held


def widgets(session: Session, now: datetime, first_day: int = 0) -> dict[str, dict[str, dict]]:
    """`{stretch: {key: the page's figure, chart or list}}`, what is nothing left out, as on the page."""
    desk = Desk(stats_book.book(session, now), session, now, first_day)
    out = {}
    for name in (FORTNIGHT, YEAR, WHOLE):
        keys = frozenset(key for asked in WIDGETS.values() for one, key in asked if one == name)
        out[name] = _marks(Sheet(desk, span(name, now), only=keys, top=MOST, few=1))
    return out
