"""A time in the user's words, resolved to an instant by the app (INBOX 527).

AGENT_SKILLS_REFORM, "The harness does the work the model is worst at",
decided 2026-09-21: a tool argument is either intent, which only the model can
supply, or a fact the app can compute. "Remind me two hours before midnight" is
intent; `2026-09-21T22:00+10:00` is arithmetic, and the owner's transcript has
a model getting exactly that a day wrong. So `set_reminder` takes the phrase
and this module does the arithmetic, against the user's own clock, with no
model and no network.

What it reads, all case-insensitive and combinable ("next Friday at 3pm",
"tomorrow evening", "two hours before midnight"):

- an ISO date-time (the escape hatch a model with a real date can still use);
  without an offset it is the user's local time, never UTC;
- "in 20 minutes", "in half an hour", "in 3 days" (`reminder_parser`);
- N minutes/hours before or after another time ("before midnight");
- a day: today, tonight, tomorrow, the day after tomorrow, a weekday (this,
  on, next), next week, an ISO date, "5 October" or "October 5";
- a time: 9am, 9:30 pm, 21:00, "at 9", noon, midday, midnight, and the parts
  of a day (morning 9:00, afternoon 15:00, evening 18:00, night 20:00).

Rules a reader can argue with, written down so they are at least consistent:
a bare hour 1 to 6 is afternoon, 7 to 11 morning (tonight and evening make it
pm); a time with no day that has passed today is tomorrow; a day with no time
is 9:00; midnight belongs to the night of the day it is said with, so
"midnight" on its own is the coming one and "tomorrow at midnight" is the
night of tomorrow; "next Friday" is the Friday of next week, as in
`entry/timewords`; a weekday that is today, at a time already past, is next
week's. Returns None for anything it does not read, never a guess.

The reading itself lives in `ai/recognise.py` since CHAT_PLAN decision 46
(one recogniser suite): this module keeps its names and signatures for the
callers that use them, and reads nothing itself (`tests/test_one_reader.py`).
"""

from __future__ import annotations

import re
from datetime import date, datetime

from tessellate.ai.day_sense import still_stands, tells_the_day
from tessellate.ai.recognise import find, only_window_leftover, recognise, resolve, span, window
from tessellate.ai.recognise_questions import days_since
from tessellate.ai.recognise_reminders import parse_reminder_text
from tessellate.core.lazyre import lazy_compile

#: The names callers import from here; the re-export is deliberate (CodeQL reads an
#: unlisted re-export as an unused import).
__all__ = ["days_since", "find", "only_window_leftover", "parse_reminder_text", "resolve", "span", "still_stands", "tells_the_day", "window"]


def last_day(text: str, now: datetime) -> date | None:
    """The day `text` names in a field of days gone by: "1 june" and "friday" are the last ones, "june" its first day."""
    for found in recognise(text, now=now, tense="past"):
        if found.kind == "range":
            return found.value[0]
        if found.kind in ("date", "datetime"):
            return found.value.date() if isinstance(found.value, datetime) else found.value
    return None


_WAS_DONE = lazy_compile(r"\b(?:was|were|had|did|went|last|\w{3,}ed)\b", re.IGNORECASE)
_GOES_ON = lazy_compile(
    r"\b(?:next|due|until|till|again|will|every|each|yearly|annual(?:ly)?|monthly|weekly|daily|booked|scheduled|planned|moved|expires?|renew\w*|runs? out|ends?|is|are|in \d+|(?:every|once|twice) an?|an? year)\b",
    re.IGNORECASE,
)
_NEXT = lazy_compile(r"\b(?:next|upcoming|coming up|due (?:again|for))\b", re.IGNORECASE)


def asks_next(question: str) -> bool:
    """Whether the day asked for is one to come: the next service, not the last."""
    return bool(_NEXT.search(question))


def is_over(text: str) -> bool:
    """Whether a line tells of something done, with no day to come in it: "serviced in March"."""
    return bool(_WAS_DONE.search(text) and not _GOES_ON.search(text))
