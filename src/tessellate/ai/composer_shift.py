"""A window moved off the one the turn before named (F13 h, fable-composer-1110).

"and the week before?" after "what did I write last week" is that question over the
week earlier; "what else is on that week?" after an answer about a dated thing asks for
the agenda of that thing's week. Both are rewritten to a plain question the ordinary
readers already answer ("... from 26 October to 1 November", "what is due between
16 November and 22 November"); nothing here searches or writes. None when the turn is neither, or the
turn before named no window and no day.
"""

from __future__ import annotations

import calendar
import re
from datetime import date, timedelta

from tessellate.ai import realise, recognise_questions
from tessellate.core.calendar_words import day_said
from tessellate.core.lazyre import lazy_compile

_NUMBERS = {"a": 1, "one": 1, "two": 2, "three": 3, "four": 4}
_LEAD = r"^\s*(?:(?:and|but|so|ok|okay)[, ]+)*(?:(?:what|how) about\s+)?"
_SHIFT = lazy_compile(
    _LEAD + r"(?:the\s+)?(?:(?P<n>\d+|a|one|two|three|four)\s+)?(?P<unit>day|week|month)s?\s+(?P<dir>before|after|earlier|later|prior)"
    r"(?:\s+(?:that|it|then))?\s*[?.!]*$",
    re.I,
)
_STEP = lazy_compile(_LEAD + r"(?:the\s+)?(?P<dir>previous|next|following|preceding)\s+(?P<unit>day|week|month)\s*[?.!]*$", re.I)
_THAT = lazy_compile(_LEAD + r"what else (?:is|was|'s) (?:on|happening|going on) (?:that|the same) (?P<unit>day|week)\s*[?.!]*$", re.I)
#: "any other notes around that time", "what else around then", "near then" (INBOX 1739):
#: the notes a few days either side of the day the turn before named.
_NEAR = lazy_compile(
    _LEAD + r"(?:(?:are there |is there |do i have |did i write |what )?(?:any|anything|something)?\s*(?:(?:other|more|else)\s+)*(?:notes?|stuff|things?|entries)?\s*)"
    r"(?:and\s+)?(?:(?:what about|how about)\s+)?(?:(?:around|near|nearby|close to|within a few days of|about)\s+)"
    r"(?:that\s+(?:time|day|date|week)|then|the same (?:time|day|week))\s*[?.!]*$",
    re.I,
)
_BACK = {"before", "earlier", "prior", "previous", "preceding"}
#: "what else did I do that week", "notes I made or updated that day" (L-chat-310):
#: the unit of the window the turn before asked about, said as its days.
_THAT_UNIT = lazy_compile(r"\b(?:(?:during|in|on|over|for|across|throughout) )?(?:that|the same) (?P<unit>day|week|weekend|fortnight|month)\b", re.I)


#: A typed command that lists a day's notes, as the sentence it stands for: "how about the day before that?" after
#: "/yesterday" moves the day that sentence names (the owner, 2026-12-25: it was answered with an unrelated note).
_COMMAND = {
    "today": "what did I write today", "yesterday": "what did I write yesterday", "thisweek": "what did I write this week",
    "made": "what did I write {}", "edited": "what did I edit {}",
}
_TYPED = lazy_compile(r"^\s*/(?P<name>[a-z]+)\b\s*(?P<arg>.*)$", re.I)


def asked_plainly(previous: str) -> str:
    """The turn before in words when it was a command about a day ("/made last week"), else as it was typed."""
    typed = _TYPED.match(previous)
    said = _COMMAND.get(typed.group("name").lower()) if typed else None
    return " ".join(said.format(typed.group("arg")).split()) if said else previous


def _said(day: date, today: date) -> str:
    return realise.localised_days(day_said(day, today))


def _months(day: date, count: int) -> date:
    index = day.year * 12 + day.month - 1 + count
    year, month = divmod(index, 12)
    return date(year, month + 1, min(day.day, calendar.monthrange(year, month + 1)[1]))


def _moved(first: date, last: date, unit: str, count: int) -> tuple[date, date]:
    if unit == "month":
        whole = first.day == 1 and last.day == calendar.monthrange(last.year, last.month)[1]
        moved_first = _months(first, count)
        return (moved_first, date(moved_first.year, moved_first.month, calendar.monthrange(moved_first.year, moved_first.month)[1])) if whole else (moved_first, _months(last, count))
    days = timedelta(days=count * (7 if unit == "week" else 1))
    return first + days, last + days


def _shifted(text: str, previous: str, today: date) -> str | None:
    found = _SHIFT.match(text) or _STEP.match(text)
    window = recognise_questions.question_day(previous, today) if found else None
    if not found or window is None:
        return None
    first, last, _phrase, start, end = window
    raw = (found.groupdict().get("n") or "1").lower()
    count = int(raw) if raw.isdigit() else _NUMBERS.get(raw, 1)
    unit = found.group("unit").lower()
    if unit == "day" and first != last:
        #: "the day before that" after a week is one day at its edge, not the week a day over.
        first = last = first if found.group("dir").lower() in _BACK else last
    first, last = _moved(first, last, unit, -count if found.group("dir").lower() in _BACK else count)
    base = " ".join(f"{previous[:start]} {previous[end:]}".split()).rstrip(" ?.!")
    return f"{base} on {_said(first, today)}?" if first == last else f"{base} from {_said(first, today)} to {_said(last, today)}?"


def _around(text: str, previous: str, today: date) -> str | None:
    if not _NEAR.match(text):
        return None
    window = recognise_questions.question_day(previous, today)
    if window is None:
        return None
    first, last = window[0], window[1]
    return f"what else did I write around {_said(first + (last - first) / 2, today)}?"


def frame_window(asked: str, today: date) -> list[str]:
    """The window the question named, as [first, last] ISO days for the turn's frame, [] when it named none."""
    window = recognise_questions.question_day(asked, today)
    return [window[0].isoformat(), window[1].isoformat()] if window else []


def _week_day(frame: dict, today: date) -> date | None:
    """The day "that week" is of: the first date still to come (the week the chip offers), else the first date, else the window's start."""
    days = [d for d in frame.get("dates") or [] if isinstance(d, str)]
    days = sorted(d for d in days if d > today.isoformat())[:1] or days or [d for d in frame.get("window") or [] if isinstance(d, str)][:1]
    try:
        return date.fromisoformat(days[0]) if days else None
    except ValueError:
        return None


def week_of(frame: dict, today: date) -> tuple[date, date] | None:
    """The Monday and Sunday of the week "what else is on that week?" asks after an answer with `frame`, None without a day."""
    day = _week_day(frame or {}, today)
    monday = day - timedelta(days=day.weekday()) if day else None
    return (monday, monday + timedelta(days=6)) if monday else None


def _that_week(text: str, last: dict, today: date) -> str | None:
    found = _THAT.match(text)
    day = _week_day((last or {}).get("frame") or {}, today) if found else None
    if not found or day is None:
        return None
    if found.group("unit").lower() != "week":
        return f"what's on {_said(day, today)}?"
    monday, sunday = week_of((last or {}).get("frame") or {}, today) or (day, day)
    #: The year on the second end only: it belongs to both (`recognise_windows._shared_year`); on both ends the window misses.
    first = _said(monday, today).removesuffix(f" {monday.year}")
    return f"what is due between {first} and {_said(sunday, today)}?"


def _unit_days(unit: str, first: date, last: date) -> tuple[date, date] | None:
    """The days "that <unit>" names after a window of `first` to `last`: the
    window itself when it is already that long, else the unit holding its first day."""
    if unit == "day":
        return (first, last) if first == last else None
    if unit == "week":
        return (first, last) if 1 <= (last - first).days <= 7 else (first - timedelta(days=first.weekday()), first - timedelta(days=first.weekday()) + timedelta(days=6))
    if unit == "fortnight":
        return (first, last) if 7 < (last - first).days <= 14 else (first - timedelta(days=first.weekday()), first - timedelta(days=first.weekday()) + timedelta(days=13))
    if unit == "weekend":
        saturday = first - timedelta(days=1) if first.weekday() == 6 else first + timedelta(days=(5 - first.weekday()) % 7)
        return saturday, saturday + timedelta(days=1)
    return first.replace(day=1), date(first.year, first.month, calendar.monthrange(first.year, first.month)[1])


def _that_unit(text: str, previous: str, today: date) -> str | None:
    found = _THAT_UNIT.search(text)
    window = recognise_questions.question_day(previous, today) if found else None
    days = _unit_days(found.group("unit").lower(), window[0], window[1]) if window else None
    if not days:
        return None
    first, last = days
    said = f"on {_said(first, today)}" if first == last else f"from {_said(first, today)} to {_said(last, today)}"
    return " ".join(f"{text[:found.start()]} {said} {text[found.end():]}".split()).rstrip(" ?.!") + "?"


def follow(text: str, previous: str, last: dict, today: date) -> str | None:
    """The plain question `text` stands for after `previous`, or None."""
    return _shifted(text, previous, today) or _that_week(text, last, today) or _around(text, previous, today) or _that_unit(text, previous, today)


def moves(text: str, history: list[dict], today: date) -> bool:
    """Whether "and the day before?" moves the day the last question named ("what did I write yesterday")."""
    turn = (history or [{}])[-1]
    return follow(text, asked_plainly(str(turn.get("question") or "").strip()), turn, today) is not None
