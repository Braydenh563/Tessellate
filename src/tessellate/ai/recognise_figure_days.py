"""The days a note says in figures ("82kg on 25/11"), for a reader of what is written beside them."""

from __future__ import annotations

import re
from datetime import date

from tessellate.ai.recognise import _DATE_ORDER, _numeric_dates
from tessellate.core.lazyre import lazy_compile

#: Where a bare "25/11" beside a figure is a day and not a score: opening the line, in brackets, after "on", or straight
#: after another figure ("82kg 25/11").
_DAY_PLACE = lazy_compile(r"^\W*$|\(\s*$|\b(?:on|from|for)\s+$|\d\S*(?: [^\W\d_]{1,10},)?\s+$", re.I)


def date_order() -> str:
    """The order the person set for a date in figures: "day", "month" or "auto"."""
    return _DATE_ORDER["setting"]


def days_in_figures(text: str, on: date) -> list[tuple[int, int, str]]:
    """(start, end, ISO day) of each day a note written on `on` says in figures ("on 25/11"), as `recognise_windows.find`
    gives a phrase; the day is "" when it could be either of two and the person has set no order."""
    if "/" not in text and "." not in text and "-" not in text:
        return []
    out = []
    for start, end, readings in _numeric_dates(text.lower(), on, None, "past"):
        if text[start:end].count("/") == 1 and not (_DAY_PLACE.search(text[:start]) and text[end:end + 1] not in ("0", "%")):
            continue
        out.append((start, end, "" if len(readings) > 1 and date_order() == "auto" else readings[0][0].isoformat()))
    return out
