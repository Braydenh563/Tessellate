"""A holiday or a bare weekend as a time phrase: the preposition it takes and the year a pointed one names. Moved from `recognise_windows`."""

from __future__ import annotations

import re
from datetime import date

from tessellate.core.lazyre import lazy_compile

#: The preposition a holiday or a bare weekend takes (audit 1031 C3: "nothing
#: went into your notes Christmas" had none).
HOLIDAY_PREP = {
    "christmas": "at Christmas", "xmas": "at Christmas", "easter": "at Easter", "new year": "at New Year",
    "new year's": "at New Year", "halloween": "on Halloween", "thanksgiving": "at Thanksgiving",
    "boxing day": "on Boxing Day", "valentine's day": "on Valentine's Day", "new year's day": "on New Year's Day",
    "new year's eve": "on New Year's Eve", "christmas eve": "on Christmas Eve", "christmas day": "on Christmas Day",
    "the weekend": "over the weekend", "weekend": "over the weekend",
}


def holiday_said(low: str) -> str:
    return HOLIDAY_PREP.get(low.removeprefix("on ").removeprefix("at ").removeprefix("for ").strip(), "")


POINTED_HOLIDAY = lazy_compile(r"(?:last|next|this) (?:christmas(?: day| eve)?|new year'?s? (?:day|eve)|new year|easter(?: sunday| monday)?|good friday|boxing day|thanksgiving(?: day)?)", re.I)


def with_holiday_year(phrase: str, day: date | None) -> str:
    """"last Christmas" as "last Christmas (2025)": a holiday asked by pointer names its year, so the answer says which one
    it read (W8B 1111). Any other phrase, or no day, is left as it is."""
    return f"{phrase} ({day.year})" if day is not None and POINTED_HOLIDAY.fullmatch(" ".join(phrase.split())) else phrase
