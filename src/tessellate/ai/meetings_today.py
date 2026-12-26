"""A day's meetings, for the morning briefing and the dashboard's day: neither read them, so a day of three meetings was
"Nothing is due"."""

from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from tessellate.ai import realise
from tessellate.entry import meeting_people, meeting_reminder, people, task_lines
from tessellate.entry import meetings as shape
from tessellate.entry.meeting_people import Meeting

#: Open items carried from the last one: the sheet has the rest.
OPEN_SHOWN = 2


def among(meetings: list[Meeting], day: date) -> list[Meeting]:
    """A day's meetings, by their time; one with no time comes first."""
    return sorted((m for m in meetings if m.starts.date() == day), key=lambda m: m.starts)


def on(session: Session, day: date) -> list[Meeting]:
    return among(meeting_people.every(session), day)


def is_its_own(session: Session, reminder, meetings: list[Meeting]) -> bool:  # noqa: ANN001
    """Whether a reminder is one of these meetings' own, which its row already says."""
    return any(reminder.entry_id == m.id and meeting_reminder.is_of(reminder, m.content) for m in meetings)


def _who(meeting: Meeting) -> str:
    return f", with {realise.join_items(list(meeting.attendees))}" if meeting.attendees else ""


def _time(meeting: Meeting) -> str:
    return f"{meeting.starts:%H:%M}" if ":" in meeting.at else ""


def _still_open(session: Session, meeting: Meeting) -> str:
    last = meeting_people.last_time(meeting, people.known(session), meeting_people.every(session))
    left = [task_lines.said(a["text"]) for a in shape.action_items(last.content) if not a["done"]] if last else []
    more = f", and {len(left) - OPEN_SHOWN} more" if len(left) > OPEN_SHOWN else ""
    return f". Still open from last time: {'; '.join(left[:OPEN_SHOWN])}{more}" if left else ""


def briefing(session: Session, meetings: list[Meeting]) -> list[str]:
    """The briefing's part: a line each, with its time, who is coming and what the last one left open."""
    if not meetings:
        return []
    rows = [f"- [{m.title}](#/notes/{m.id}){', ' + _time(m) if _time(m) else ''}{_who(m)}{_still_open(session, m)}" for m in meetings]
    return ["**Meetings today**", *rows]


def digest(session: Session, day: date, most: int) -> list[dict]:
    """The dashboard's lines: each meeting's title opens its note."""
    meetings = on(session, day)
    lines = [
        {"part": "meetings", "kind": "meeting", "links": [m.title], "source": {"entry_id": m.id},
         "text": f"{m.title}{' at ' + _time(m) if _time(m) else ''}{_who(m)}."}
        for m in meetings[:most]
    ]
    if (more := len(meetings) - most) > 0:
        lines[-1]["text"] = f"{lines[-1]['text'][:-1]}, and {realise.count_noun(more, 'more meeting')} today."
    return lines
