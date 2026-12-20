"""How an answer says a clock time, following Settings' `time_format` (L-chat-335)."""

from __future__ import annotations

import re
from datetime import datetime

#: The clock the person chose: "12", "24" or "auto" (the house 12 hour style, "7pm").
_TIME_FORMAT = {"setting": "auto"}


def configure_time_format(setting: str | None) -> None:
    _TIME_FORMAT["setting"] = setting if setting in ("12", "24") else "auto"


def clock_time(at: datetime) -> str:
    """The one way an answer says a time: "7pm" or "7:30pm" on a 12 hour clock, "19:00" on a 24 hour one."""
    if _TIME_FORMAT["setting"] == "24":
        return f"{at:%H:%M}"
    mark = "pm" if at.hour >= 12 else "am"
    return f"{at.hour % 12 or 12}{f':{at.minute:02d}' if at.minute else ''}{mark}"


#: Words of a relative or numbered day ("last week", "on monday", "in march"): not a name a note could say.
_RELATIVE = re.compile(
    r"\b(?:today|tonight|tomorrow|yesterday|this|next|last|ago|week\w*|month\w*|days?|morning|afternoon|evening|night"
    r"|(?:mon|tues|wednes|thurs|fri|satur|sun)day|january|february|march|april|may|june|july|august|september|october|november|december)\b"
)
_LEAD = re.compile(r"^(?:(?:on|for|at|in|during|by)\s+)+", re.I)


def phrase_words(when_phrase: str) -> str:
    """The day's own words, lower case ("on Christmas Day" is "christmas day"), or "" for a numbered or relative day."""
    said = _LEAD.sub("", (when_phrase or "").strip().lower())
    named = said[:-4] if said.endswith(" day") else said
    return said if said and re.fullmatch(r"[a-z' ]{4,40}", said) and not _RELATIVE.search(named) else ""
