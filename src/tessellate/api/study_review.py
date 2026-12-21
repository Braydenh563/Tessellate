"""Spaced review of the quizzes and flashcard decks kept in the Library (L-chat-828).

Each saved set carries a review record in its study mark (`study_sets`):
`{"box": 1..6, "due": "YYYY-MM-DD"}`, a Leitner box over the whole set. A
quiz scored at four in five or better, or a deck run to the end with every
card marked got it, moves up a box and waits longer (1, 3, 7, 14, 30, 60
days); a weaker quiz goes back to box 1, due tomorrow. A set never reviewed
is due the day after it was made. "What's due for review" lists the sets due
today, oldest due first, each with the line that starts it as a chip
(`study_sets.review_events`, which reads the Library). The same with a model
or none (CHAT_PLAN decision 75): the schedule is data.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta

INTERVALS = (1, 3, 7, 14, 30, 60)
PASS = 0.8

_ASKED = re.compile(
    r"^(?:(?:so|ok|okay|and|now|please|hey)\s+)*(?:"
    r"what(?:'s| is| are)?\s+(?:due|up)\s+(?:for|to)\s+(?:review|revision|study(?:ing)?|revise)"
    r"|what\s+(?:should|do|can)\s+i\s+(?:review|revise|study)(?:\s+(?:today|now|next))?"
    r"|(?:show\s+(?:me\s+)?)?(?:my\s+)?(?:review|revision|study)\s+queue"
    r"|(?:is\s+)?any(?:thing)?\s+(?:due\s+)?(?:to|for)\s+(?:review|revise|study)(?:\s+today)?"
    r"|(?:which|what)\s+(?:flash\s?cards|decks?|quiz(?:zes)?|sets?)\s+(?:are|is)\s+due(?:\s+today)?"
    r")[?.!\s]*$",
    re.I,
)


def asked(question: str) -> bool:
    """Whether the turn asks what is due for review."""
    return bool(_ASKED.match(" ".join((question or "").split())))


def scheduled(review: dict | None, passed: bool, today: date) -> dict:
    """The review record after a run: up a box when it passed, back to box 1 when not."""
    box = min(int((review or {}).get("box") or 0) + 1, len(INTERVALS)) if passed else 1
    return {"box": box, "due": (today + timedelta(days=INTERVALS[box - 1])).isoformat(), "last": today.isoformat()}


def passed(record: dict) -> bool:
    """A quiz at four in five or better; a deck run to the end."""
    if record.get("reviewed"):
        return True
    answered = float(record.get("answered") or 0)
    return bool(answered) and float(record.get("score") or 0) / answered >= PASS


def due_day(record: dict, made: datetime | date | str | None) -> date | None:
    """When a set is next due: its review record's day, else the day after it was made."""
    raw = str((record.get("review") or {}).get("due") or "")
    if raw:
        try:
            return date.fromisoformat(raw[:10])
        except ValueError:
            return None
    day = made.date() if isinstance(made, datetime) else made if isinstance(made, date) else _day_of(made)
    return day + timedelta(days=1) if day else None


def _day_of(raw: str | None) -> date | None:
    try:
        return date.fromisoformat(str(raw or "")[:10])
    except ValueError:
        return None


def said_when(day: date, today: date) -> str:
    """"today", "yesterday", "3 days ago": how overdue a set is."""
    late = (today - day).days
    return "today" if late <= 0 else "yesterday" if late == 1 else f"{late} days ago"
