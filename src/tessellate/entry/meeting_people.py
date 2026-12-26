"""Who was in which meeting: a contact's meetings, by the day they were held, and what the next one follows on from.

Read from the notes, as the meeting is (`entry/meetings.py`): nothing is stored, so a changed date or a name taken off
is right the next time it is asked. An attendee is written as people say it ("Priya"), so a first name counts for the
one contact it can mean (`entry/people.Directory`), and for nobody where two share it."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import datetime, time, timedelta
from functools import cached_property

from sqlalchemy.orm import Session

from tessellate.core import config, deps
from tessellate.entry import meetings as shape
from tessellate.entry import people
from tessellate.entry.manager_text import extract_title, plain_label, readable_content
from tessellate.repo import references

#: Meetings a contact's page lists; the notes naming them follow below.
MOST = 8
#: A title that is only the word and its day ("Meeting 2026-10-07 14:00") names no series.
_DATED = re.compile(r"\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2})?")
#: How long a meeting or an event is that says no end of its own.
USUAL = timedelta(hours=1)


def title_of(content: str) -> str:
    return extract_title(content) or plain_label(content, 60)


@dataclass(frozen=True)
class Meeting:
    id: int
    title: str
    #: As written: "2026-10-07 14:00", a day alone, or "" for none; when it was finished, where that was sooner.
    at: str
    attendees: tuple[str, ...]
    content: str
    #: When Finish was pressed, None for one nobody has finished.
    over: datetime | None = None

    @property
    def starts(self) -> datetime | None:
        return shape.starts(self.at)

    @cached_property
    def ends(self) -> datetime | None:
        """When it is over: once it is finished, else after an hour or as long as its agenda says, or with the day
        where it has no time."""
        start = self.starts
        if start is None:
            return None
        planned = timedelta(minutes=sum(shape.read_point(row)["minutes"] or 0 for row in shape.section_items(self.content, shape.AGENDA))) if " min" in self.content else USUAL
        usual = start + max(USUAL, planned) if ":" in self.at else datetime.combine(start.date(), time.max)
        return min(self.over, usual) if self.over else usual

    @property
    def series(self) -> str:
        """The name the meetings of one series share, "" when it is only "Meeting"."""
        name = " ".join(_DATED.sub(" ", self.title).split()).casefold()
        return "" if name == shape.MEETING_TYPE.casefold() else name


def read(entry) -> Meeting:  # noqa: ANN001
    content = readable_content(entry)
    finished = shape.finished_at(content)
    over = shape.starts(finished) if finished else None
    meeting = Meeting(entry.id, title_of(content), shape.meeting_date(content), tuple(shape.attendees(content)), content, over)
    #: Held early, or on a day with no time: it was held when Finish says so, not when its date comes.
    early = over and meeting.starts and over < (meeting.starts if ":" in meeting.at else meeting.ends)
    return replace(meeting, at=finished) if early else meeting


def now() -> datetime:
    """The reader's own clock with no zone, as a meeting's date is written."""
    return config.user_now(deps.get_config()).replace(tzinfo=None)


def every(session: Session) -> list[Meeting]:
    """Every meeting that may be shown: not a private or a binned one, nor one with no date."""
    held = (read(e) for e in references.entries_holding(session, "%meeting%") if not e.is_board and shape.is_meeting(e.content or ""))
    return [meeting for meeting in held if meeting.starts]


def _met(meeting: Meeting, directory: people.Directory, person: people.Person) -> bool:
    return any(directory.named(name) == person for name in meeting.attendees)


def met(session: Session, contact_id: int) -> list[Meeting]:
    """Every meeting a contact was named at, newest first."""
    directory = people.known(session)
    person = next((p for p in directory.people if p.contact == contact_id), None)
    mine = [m for m in every(session) if _met(m, directory, person)] if person else []
    return sorted(mine, key=lambda m: m.starts, reverse=True)


def of(directory: people.Directory, person: people.Person | None, meetings: Iterable[Meeting]) -> list[dict]:
    """A person's meetings, those to come first (soonest first), then those held, the last one first."""
    if person is None:
        return []
    mine = [m for m in meetings if _met(m, directory, person)]
    at = now()
    coming = sorted((m for m in mine if m.ends >= at), key=lambda m: m.starts)
    held = sorted((m for m in mine if m.ends < at), key=lambda m: m.starts, reverse=True)
    return [{"id": m.id, "title": m.title, "at": m.at, "coming": m in coming} for m in [*coming[: MOST // 2], *held][:MOST]]


def with_contact(session: Session, contact_id: int) -> list[dict]:
    """The meetings of one contact, for their page."""
    directory = people.known(session)
    return of(directory, next((p for p in directory.people if p.contact == contact_id), None), every(session))


def _who(meeting: Meeting, directory: people.Directory) -> set:
    return {directory.named(name) or name.strip().casefold() for name in meeting.attendees}


def last_time(meeting: Meeting, directory: people.Directory, meetings: Iterable[Meeting]) -> Meeting | None:
    """The one this follows on from: the latest before it of the same name, else with exactly the same people."""
    starts = meeting.starts or now()
    before = sorted((m for m in meetings if m.id != meeting.id and m.starts < starts), key=lambda m: m.starts, reverse=True)
    who = _who(meeting, directory)
    series = next((m for m in before if m.series and m.series == meeting.series), None)
    return series or next((m for m in before if who and _who(m, directory) == who), None)
