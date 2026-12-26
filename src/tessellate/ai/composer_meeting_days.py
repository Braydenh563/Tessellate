"""A meeting's own date among the dated things (`composer_plan.Event`). Its note holds "date: 2026-12-27 14:00" in the
block at its top, which the sentence reader listed as "Date: 2026-12-27 14:00": the row is its title and its time.

The notes' own modules are read when a row is, so the composer still imports without the database."""

from __future__ import annotations

import re
from dataclasses import replace
from datetime import date

from tessellate.ai import clock_words, study
from tessellate.ai.composer_day_part import UNTIMED
from tessellate.core import request_words
from tessellate.core.lazyre import lazy_compile

NOUN = "meeting"

#: "what meetings do I have this week", "any meetings tomorrow", "my meetings", with or without a window named.
_ASKED = lazy_compile(
    rf"^{request_words.PLAN_LEAD}(?:(?:what|which)|(?P<yes>(?:do i have|have i got|are there|is there|got)?\s*any)|(?:show|list|tell|give)(?: me)?(?: all)?(?: my| the)?|my|all my)"
    r"(?: other| more)? meetings?\b(?: (?:do i have|have i got|i have|are there|are|is|coming up|ahead|planned|scheduled|booked|on|in|for|my calendar|the calendar))*(?P<when>.{0,40}?)\W*$", re.I)


def body(content: str) -> str:
    """The text whose sentences are read for days: a meeting's block is its row's, everybody else's stays."""
    from tessellate.entry import meetings as shape
    from tessellate.entry import properties

    return properties.strip(content) if shape.is_meeting(content) else content


def row(content: str) -> tuple[date, str, str, int] | None:
    """(day, title, "2pm", minute of the day) of a meeting note; None for any other."""
    from tessellate.entry import meetings as shape

    if not shape.is_meeting(content):
        return None
    at = shape.meeting_date(content)
    starts, title = shape.starts(at), study.title_of(content)
    if starts is None or not title:
        return None
    timed = ":" in at
    return starts.date(), title, clock_words.clock_time(starts) if timed else "", starts.hour * 60 + starts.minute if timed else UNTIMED


def folded(kept: list, meeting) -> bool:  # noqa: ANN001
    """A meeting whose own reminder is already listed is that row, which keeps its Done and Snooze."""
    for i, there in enumerate(kept):
        if there.kind == "reminder" and there.note_id == meeting.note_id and (there.day, there.minute) == (meeting.day, meeting.minute):
            kept[i] = replace(there, noun=NOUN)
            return True
    return False


def unfolded(kept: list, notes: list) -> list:
    """The note rows that are not a kept reminder's own meeting."""
    return [e for e in notes if e.noun != NOUN or not folded(kept, e)]


def asked(text: str) -> re.Match | None:
    """A question about meetings as such: anything left after the window's words is a subject ("with Priya about the boat")."""
    found = _ASKED.match(text)
    return None if found and re.search(r"\b(?:with|about|from|where|that|notes?)\b", found.group("when"), re.I) else found
