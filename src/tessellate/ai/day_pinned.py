"""A day a note tells from the day it was written, said as the day it meant (L-chat-8402).

"Boiler man coming tomorrow morning", written on 16 December, is "coming on the morning of 17 December" whenever it is
read. One place for every shape: the recogniser reads the phrase from the note's own day ("in a fortnight", "a week on
Friday", "last night", "the 20th"), and what it found is said with its date, and its year when that is another one. The
digest (`composer_day_said._pin`) adds how far back a gone day is; a sentence told in the second person
(`realise.pin_deictic`) takes the date alone. A week, a month or a year told that way is `composer_day_said._PIN`'s.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import replace
from datetime import date, datetime, time

from tessellate.ai import day_sense
from tessellate.core import text_memo
from tessellate.core.calendar_words import MONTH_ALT, MONTHS_SHORT, WEEKDAY_ALT, day_said, month_said
from tessellate.core.lazyre import lazy_compile

_SHORT = "|".join(MONTHS_SHORT)
#: A date said in full stands on any day: a month's name, a year, figures with a stroke, a weekday (`_pin_weekdays`).
_STANDS = lazy_compile(rf"\b(?:{MONTH_ALT}|{_SHORT})\b|\d{{4}}|\d[/.-]\d|^(?:at )?(?:(?:\d{{1,2}}(?:[:.]\d\d)?\s?(?:[ap]m)?|noon|midday|midnight) )?(?:(?:on|this|next|last|by|coming) )*(?:{WEEKDAY_ALT})\b", re.I)
_PART = lazy_compile(r"\b(?P<part>morning|afternoon|evening|night|tonight)\b", re.I)
_CLOCK = lazy_compile(r"\s(?:at .+|\d{1,2}(?:[:.]\d\d)?\s?(?:[ap]m)?|noon|midday|midnight)$", re.I)
#: Words that take the day bare: "until 20 December", never "until on 20 December"; "Wednesday the 11th" is "Wednesday 11 November".
_LEADS = lazy_compile(rf"\b(?P<w>{WEEKDAY_ALT}|by|until|till|before|after|from|since|for|to|of|on|around|about|past|than)\s+$", re.I)
_AT = lazy_compile(r"\bat\s+$", re.I)
#: Counted in months or years, no one day is meant; "a couple of weeks" is about that day.
_IN_MONTHS = lazy_compile(r"\b(?:month|year)s?\b(?<!the month)", re.I)
_ABOUT = lazy_compile(r"\b(?:couple|few)\b", re.I)
#: A capitalised "Tomorrow" mid-list is a title ("Tomorrow and Tomorrow and Tomorrow"), not the day (R9-5).
_AFTER_A_STOP = ".!?:;-([*\n"
#: "The last week of term": a span of something else (L-chat-331).
_OF_SOMETHING = lazy_compile(r"^\s+of\b", re.I)
#: "The 20th is bin day": the day is the thing told, and takes no "on".
_IS_THE_SUBJECT = lazy_compile(r"\s+(?:is|was|will be|works|suits)\b", re.I)
_TOLD_AHEAD = lazy_compile(r"(?:tomorrow|tonight|later today)\b", re.I)

#: A week, a month or a year told from the note's own day.
_POINTED = lazy_compile(r"\b(?:this|next|last) (?:week|weekend|month|year)\b(?! of\b)", re.I)

#: "5 km in 28 minutes", "done in 3 hours": how long it took, not when.
_TOOK = lazy_compile(r"^in\s+(?:\S+\s+){1,3}(?:min(?:ute)?s?|h(?:ou)?rs?|sec(?:ond)?s?)$", re.I)

Say = Callable[[str, date, date], str]


@text_memo.lru(4096)
def _read(text: str, written: date) -> tuple:
    from tessellate.ai import recognise

    return tuple(_past_weekday(s) for s in recognise.recognise(text, now=datetime.combine(written, time(12))) if not s.rank and s.kind in ("date", "datetime"))


#: "On Wednesday the 23rd" keeps its weekday: only "the 23rd" is said again.
_WEEKDAY_THE = lazy_compile(rf"^(?:on )?(?:{WEEKDAY_ALT}),? (?=the \d)", re.I)


def _past_weekday(found):  # noqa: ANN001, ANN202
    lead = _WEEKDAY_THE.match(found.text)
    return replace(found, start=found.start + lead.end(), text=found.text[lead.end():]) if lead else found


def _in_a_title(text: str, found) -> bool:  # noqa: ANN001
    before = text[: found.start].rstrip()
    return found.text[:1].isupper() and bool(before) and before[-1] not in _AFTER_A_STOP


def from_its_day(text: str, written: date) -> list:
    """The days in `text` told from the day it was written, last first."""
    return [
        found for found in reversed(_read(text, written))
        if not _STANDS.search(found.text) and not _TOOK.match(found.text) and not _in_a_title(text, found) and not _OF_SOMETHING.match(text[found.end:])
        and day_sense.tells_the_day(text, found.start, found.end)
    ]


def day_of(found) -> date:  # noqa: ANN001
    return found.value.date() if isinstance(found.value, datetime) else found.value


def _named(found, today: date) -> str:  # noqa: ANN001
    """The day as it is said after "on": "17 December at 3pm", "the morning of 17 December", "January 2027"."""
    day = day_of(found)
    if _IN_MONTHS.search(found.text):
        return month_said(day, today)
    clock = _clock(found)
    part = None if clock else _PART.search(found.text)
    return f"{'the ' + part['part'].lower().removeprefix('to') + ' of ' if part else ''}{day_said(day, today)}{clock}"


def _not_yet_said(text: str, written: date, said: list[str]) -> list:
    """"About four months ago", said here of a week gone by, counts from today: it is not read again from the note's day."""
    told = [(at, at + len(words)) for words in said if (at := text.find(words)) >= 0]
    return [f for f in from_its_day(text, written) if not any(start < f.end and f.start < end for start, end in told)]


def pinned(text: str, written: date, today: date, say: Say | None = None, gone: list[str] | None = None) -> tuple[str, bool]:
    """`text` with each such day said as its date, and whether a plan for a day now gone was among them. `say` words a
    gone day ("three weeks ago, on 5 December"); what it said is added to `gone`,
    and what is there already stays as it is said."""
    planned = False
    for found in _not_yet_said(text, written, gone or []):
        day = day_of(found)
        if written == today and (day == today or found.text.lower() != "yesterday"):
            continue  # today's "today" and "tomorrow" are still true (INBOX 1461)
        named, before, after = _named(found, today), text[: found.start], text[found.end:]
        if _AT.search(before):
            before = _AT.sub("", before)
        elif _LEADS.search(before):
            text = f"{before}{named}{after}"
            continue
        said = _undated(text, found, named)
        if not said:
            said, ahead = f"on {named}", bool(_TOLD_AHEAD.match(found.text))
            if day < today and (day <= written or ahead):
                said = _gone(say(said, day, today), said, found) if say else said
                (gone if gone is not None else []).append(said)
                planned = planned or ahead
        text = _put(before, said, after, found.text[:1].isupper())
    return text, planned


def _undated(text: str, found, named: str) -> str:  # noqa: ANN001
    """A day that is not when something happened: what still stands, a month, about then, or the day the line is of; empty for a plain day."""
    if day_sense.still_stands(text, found.start, found.end):
        return f"as of {named}"
    if _IN_MONTHS.search(found.text):
        return f"in {named}"
    if _ABOUT.search(found.text):
        return f"around {named}"
    return named if not text[: found.start].strip() and _IS_THE_SUBJECT.match(text[found.end:]) else ""


def _put(before: str, said: str, after: str, capital: bool) -> str:
    if before.strip():
        return f"{before.rstrip()} {said}{after}"
    return f"{said[0].upper() if capital else said[0]}{said[1:]}{after}"


def _gone(worded: str, on: str, found) -> str:  # noqa: ANN001
    """A gone day in the words of the moment keeps its hour or its part of the day: "yesterday at 8", "last night",
    "a week ago, on the morning of Thursday 17 December"."""
    if on in worded:
        return worded
    if clock := _clock(found):
        return worded + clock
    if not (part := _PART.search(found.text)):
        return worded
    name = part["part"].lower().removeprefix("to")
    if ", on " in worded:
        return worded.replace(", on ", f", on the {name} of ", 1)
    return "last night" if (worded, name) == ("yesterday", "night") else f"{worded} {name}"


def _clock(found) -> str:  # noqa: ANN001
    clock = _CLOCK.search(found.text) if found.kind == "datetime" else None
    return clock[0] if clock else ""


def says_when(text: str, written: date | None) -> bool:
    """Whether `text` tells a day from its own: the answer to a "when", though it writes no date."""
    return bool(_POINTED.search(text) or from_its_day(text, written or date(2000, 1, 3)))
