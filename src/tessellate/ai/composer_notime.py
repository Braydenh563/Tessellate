"""A "what time" ask answered by a note that names the day but no time of day (R3-18): the lead says so, so the
reader is not left to wonder whether the time was missed."""

from __future__ import annotations

import re
from datetime import date

from tessellate.ai import composer_ahead

NOTE = "The note gives the day but no time."
_WHAT_TIME = re.compile(r"^\s*(?:at )?what time\b", re.I)
#: "9:30", "8am", "noon", "half past two": a clock time in words or digits.
_CLOCK = re.compile(r"\b\d{1,2}[:.]\d{2}\b|\b\d{1,2} ?(?:am|pm)\b|\b(?:noon|midday|midnight|o'clock|half past|quarter (?:past|to))\b", re.I)


#: A time said as a value ("3pm", "15:00"); `_CLOCK` above only asks whether a line has one at all.
_TIME_VALUE = re.compile(r"(?i)\b\d{1,2}(?:[.:]\d{2})? ?[ap]m\b|\b\d{1,2}:\d{2}\b|\b(?:noon|midday|midnight)\b")
_NOT_SUBJECT = frozenset("it the my our a an with of for i we".split())


def time_subject(tokens: list[str]) -> list[str]:
    """The thing a "what time is ..." asks about ("meeting", "sam"), or [] (L-chat-2400)."""
    t = tokens[1:] if tokens[:1] == ["at"] else tokens
    if t[:2] != ["what", "time"] or t[2:3] not in (["is"], ["are"]):
        return []
    return [w for w in t[3:] if w not in _NOT_SUBJECT]


def read_time(text: str, unit: str | None = None) -> str | None:
    found = _TIME_VALUE.search(text)
    return found.group(0) if found else None


def missing_time(question: str, fact: str) -> bool:
    """Whether `question` asks what time and `fact` has a day but no clock time."""
    if not _WHAT_TIME.match(question or "") or _CLOCK.search(fact or ""):
        return False
    return composer_ahead.date_in(fact, date(2000, 1, 1)) is not None


def say_noted(say_fact, out, lead, today: date, cleaned: str, question: str) -> None:  # noqa: ANN001
    """`say_fact`, then, for a "what time" ask whose note has no clock time, the line saying so."""
    say_fact(out, lead, today, question)
    if out.lines and missing_time(cleaned, lead.sentence.text):
        out.lines[-1] = f"{out.lines[-1]} {NOTE}"
