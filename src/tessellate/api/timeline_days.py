"""The later days a note names, as rows of the timeline's feed (L-timeline-10050).

A note stands at the first date it names. The others are the feed's "mention" source: one row a day, never the day
the note already stands on, each saying the line of the note that names it. The calendar draws them itself from
`also_on` (TIMELINE_PLAN decision 23), so it is not sent them.
"""

from __future__ import annotations

import re
from datetime import timedelta
from functools import partial

from sqlalchemy import Select
from sqlalchemy.orm import Session

from tessellate.core import task_line
from tessellate.repo import timeline as timeline_repo

SOURCE = "mention"

_SENTENCE = re.compile(r"(?<=[.!?])\s+")


def naming_line(text: str, phrase: str) -> str:
    """The sentence of `text` that holds `phrase` (a task keeps its box), or "" in the line the row is titled by."""
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    said = phrase.casefold()
    at = next((i for i, line in enumerate(lines) if said and said in line.casefold()), 0)
    if not at:
        return ""
    _, marker, mark, words = task_line.read(lines[at]) or ("", "", "", lines[at])
    box = f"{marker}[{mark}] " if mark else ""
    return box + next((part for part in _SENTENCE.split(words) if said in part.casefold()), words)


class LaterDays:
    """The source for one request: `page` its next rows, `counted` what the date rail counts of it."""

    def __init__(self, placed: Select, stands, since, until, tz: int) -> None:  # noqa: ANN001
        wall = timedelta(minutes=tz)
        self.query, self.date = timeline_repo.with_later_days(placed, stands)
        if since is not None:
            self.query = self.query.where(self.date.at >= since + wall)
        if until is not None:
            self.query = self.query.where(self.date.at <= until + wall)

    @property
    def counted(self) -> tuple:
        return self.query, self.date.at

    def page(self, session: Session, mark, limit: int) -> list[tuple]:  # noqa: ANN001
        """The next `limit + 1` (note, date) pairs, latest day first, past the mark."""
        return timeline_repo.later_days_page(session, self.query, self.date, mark, limit)


def later_days(has_notes: bool, without: tuple, *asked) -> LaterDays | None:  # noqa: ANN002
    """The source for a feed that holds notes, or None where `without` asks for a view that has no such rows."""
    return LaterDays(*asked) if has_notes and not any(without) else None


def page(later: LaterDays | None, session: Session, marks: dict, limit: int) -> list[tuple]:
    return later.page(session, marks.get(SOURCE), limit) if later else []


def rows_of(found: list[tuple], place: partial) -> list[dict]:
    """A feed row for each (note, date): the note's own row, on that day and known by it."""
    rows: list[dict] = []
    for entry, date in found:
        place([entry], rows, resolved={entry.id: date}, meetings=None)
        rows[-1]["key"] += f"@{rows[-1]['date']}"
        rows[-1]["_mark"] = (SOURCE, date.id)
    return rows
