"""The clock, ages and another city's time, from the figures in the ask and today's date."""

from __future__ import annotations

import datetime
import re
from zoneinfo import ZoneInfo

from tessellate.ai import utilities
from tessellate.ai.composer_figures_words import N, duration, figures, lasting, only, say

_TIME = r"(?:(\d{1,2})(?:[:.](\d{2}))? ?(am|pm)?|(noon|midday|midnight))"


def _minutes(groups: tuple) -> tuple[int, str] | None:
    """(minutes past midnight, how it was written: "12", "24" or "" when it could be either)."""
    hour, minute, half, word = groups
    if word:
        return (0 if word == "midnight" else 720), "12"
    hour, minute = int(hour), int(minute or 0)
    if minute > 59 or hour > 23 or half and not 1 <= hour <= 12:
        return None
    if half:
        return (hour % 12 + 12 * (half == "pm")) * 60 + minute, "12"
    if not groups[1]:
        return None
    return hour * 60 + minute, "24" if hour > 12 or hour == 0 else ""


def _clock_said(at: int, style: str) -> str:
    hour, minute = divmod(at % 1440, 60)
    if style == "12":
        return f"{hour % 12 or 12}{f':{minute:02d}' if minute else ''}{'pm' if hour >= 12 else 'am'}"
    return f"{hour:02d}:{minute:02d}"


# --- a clock time and a length of time ---------------------------------------------------

_PLUS = re.compile(rf"\b(?P<way>plus|add(?:ing)?|\+|after|minus|less|before|take away) ?(?=\d)|(?<=\d )\b(?P<way2>after|before|from)\b ?(?={_TIME})")


def _shifted(low: str, _today: datetime.date) -> str | None:
    """"3:40pm plus 2 hours 35 minutes", "95 minutes after 22:50"."""
    way = _PLUS.search(low)
    took = duration(low)
    if not way or not took:
        return None
    rest = low.replace(took[1], " | ", 1)
    clocks = [m for m in re.finditer(rf"\b{_TIME}\b", rest) if m[2] or m[3] or m[4]]
    if len(clocks) != 1 or figures(rest[:clocks[0].start()] + rest[clocks[0].end():]):
        return None
    read = _minutes(clocks[0].groups())
    if not read or re.search(r"\b(?:remind|meeting|appointment|alarm)\b", low):
        return None
    return _moved_on(*read, took[0], (way["way"] or way["way2"]) in ("minus", "less", "before", "take away"))


def _moved_on(start: int, style: str, by: float, back: bool) -> str | None:
    """The clock time so many minutes on, or back."""
    end = round(start - by if back else start + by)
    day = ", the next day" if end >= 1440 else ", the day before" if end < 0 else ""
    if not style and not 0 <= end < 1440:
        return None
    shown = _clock_said(end, style or "24")
    return f"**{shown}**{day}. {_clock_said(start, style or '24')} {'−' if back else '+'} {lasting(by)}."


# --- ages ----------------------------------------------------------------------------------

_WHO = r"(?:my |his |her |their )?([a-z]+)"
_TIMES_AS = re.compile(rf"\b([a-z]+) is {N}(?: years old)?,? (?:and )?{_WHO} is (?:(twice)|{N} times) as old\b")
_OLDER = re.compile(rf"\b([a-z]+) is {N} years? (older|younger) than {_WHO},? (?:who is|and \4 is) {N}\b")
_TOGETHER = re.compile(rf"\b([a-z]+) is (?:(twice)|{N} times) as old as ([a-z]+),? (?:and )?(?:their ages (?:add(?: up)? to|sum to|total)|together they are) {N}\b")
_BORN = re.compile(r"\bborn (?:in )?((?:19|20)\d\d),? (?:how old (?:will|would|am|was) (?:i|you|they|he|she)(?: be)?(?: in| by) )((?:19|20)\d\d)\b")
_IN_YEARS = re.compile(rf"\bin {N} years?,? (?:time )?([a-z]+) will be {N}\b.*?\bhow old (?:is|am) \2\b|\b{N} years ago,? ([a-z]+) was {N}\b.*?\bhow old (?:is|am) \5\b")


def _ages(low: str, _today: datetime.date) -> str | None:
    if "old" not in low and "age" not in low:
        return None
    return _as_old(low) or _older(low) or _together(low) or _born(low) or _by_then(low)


def _as_old(low: str) -> str | None:
    found = _TIMES_AS.search(low)
    if not found:
        return None
    base, times = float(found[2]), 2.0 if found[4] else float(found[5])
    asked = re.search(rf"\bhow old is {_WHO}$", low)
    if not asked or asked[1] != found[3] or not only(low, base, *([] if found[4] else [times])):
        return None
    return f"**{say(base * times)}**. {say(base)} × {say(times)}."


def _older(low: str) -> str | None:
    found = _OLDER.search(low)
    if not found or not only(low, float(found[2]), float(found[5])):
        return None
    asked = re.search(rf"\bhow old is {_WHO}$", low)
    if not asked or asked[1] != found[1]:
        return None
    gap, base = float(found[2]), float(found[5])
    age = base + gap if found[3] == "older" else base - gap
    return f"**{say(age)}**. {say(base)} {'+' if found[3] == 'older' else '−'} {say(gap)}." if age >= 0 else None


def _together(low: str) -> str | None:
    found = _TOGETHER.search(low)
    if not found:
        return None
    times, total = 2.0 if found[2] else float(found[3]), float(found[5])
    if not only(low, total, *([] if found[2] else [times])):
        return None
    young = total / (times + 1)
    return f"**{say(young * times)} and {say(young)}**. {found[1].upper() if len(found[1]) == 1 else found[1].title()} is {say(young * times)}: {say(total)} ÷ {say(times + 1)} = {say(young)} for the younger."


def _born(low: str) -> str | None:
    found = _BORN.search(low)
    if not found or not only(low, float(found[1]), float(found[2])) or int(found[2]) < int(found[1]):
        return None
    age = int(found[2]) - int(found[1])
    return f"**{age}**. {found[2]} − {found[1]}, on or after the birthday that year."


def _by_then(low: str) -> str | None:
    found = _IN_YEARS.search(low)
    if not found:
        return None
    ahead = bool(found[1])
    gap, then = float(found[1] or found[4]), float(found[3] or found[6])
    if not only(low, gap, then):
        return None
    now = then - gap if ahead else then + gap
    return f"**{say(now)}**. {say(then)} {'−' if ahead else '+'} {say(gap)}." if now >= 0 else None


# --- another city's clock ---------------------------------------------------------------

_PLACE = r"([a-z][a-z .']{1,30}?)"
_ASKS_TIME = r"what(?:'s| is)? (?:the )?time(?: is it| is that| will it be| would it be| it is)?"
_SWAPS = (
    (re.compile(rf"^(?:if |when )?(?:it'?s |it is )?{_TIME} in {_PLACE},? (?:then )?{_ASKS_TIME} (?:over )?in {_PLACE}$"), (1, 2, 3, 4), 5, 6),
    (re.compile(rf"^(?:what(?:'s| is) )?{_TIME},? {_PLACE}(?: time)? (?:in|to) {_PLACE}(?: time)?$"), (1, 2, 3, 4), 5, 6),
    (re.compile(rf"^{_ASKS_TIME} in {_PLACE},? (?:if|when) (?:it'?s |it is )?{_TIME} in {_PLACE}$"), (2, 3, 4, 5), 6, 1),
)


def _zone(low: str, today: datetime.date) -> str | None:
    for pattern, time, here, there in _SWAPS:
        if found := pattern.match(low):
            read = _minutes(tuple(found[i] for i in time)) or (int(found[time[0]]) * 60, "24") if found[time[0]] or found[time[3]] else None
            return _swapped(read, found[here].strip(), found[there].strip(), today) if read else None
    return None


def _swapped(read: tuple, here: str, there: str, today: datetime.date) -> str | None:
    a, b = utilities.zone_for(here), utilities.zone_for(there)
    if not a or not b or read[0] >= 1440:
        return None
    start = datetime.datetime(today.year, today.month, today.day, *divmod(read[0], 60), tzinfo=ZoneInfo(a))
    end = start.astimezone(ZoneInfo(b))
    days = (end.date() - start.date()).days
    day = " the next day" if days > 0 else " the day before" if days < 0 else ""
    apart = (end.utcoffset() - start.utcoffset()).total_seconds() / 60
    names = [utilities._place_said(p) for p in (utilities.place_name_for(there) or there, utilities.place_name_for(here) or here)]
    gap = f"{lasting(abs(apart))} {'ahead of' if apart > 0 else 'behind'}" if apart else "on the same time as"
    summer = " today, with summer time counted" if start.dst() or end.dst() else ""
    shown = _clock_said(end.hour * 60 + end.minute, "12")
    return f"**{shown}**{day} in {names[0]}. It is {gap} {names[1]}{summer}."


#: "a train leaves at 14:47 and arrives at 18:12": when it starts, then when it ends.
_FROM_TO = re.compile(
    rf"\b(?:leav\w*|depart\w*|sets? off|start\w*|begin\w*|began|opens?|went to (?:bed|sleep)|(?:fell|go|going) (?:to sleep|to bed|asleep)|clock(?:ed)? in|from)\b[a-z ]{{0,24}}? {_TIME}\b(?P<mid>[^0-9]*?)"
    rf"\b(?:arriv\w*|gets? (?:in|there|home)|got (?:up|in|there|home)|ends?|ended|finish\w*|clos\w*|w[oa]ke(?: up)?|wak\w*(?: up)?|clock(?:ed)? out|until|till?|to)\b[a-z ]{{0,24}}? {_TIME}(?!\w)")
_HOW_LONG = re.compile(r"\bhow (?:long|many hours|much (?:time|sleep))\b|\bhours (?:is|was) (?:that|it)\b")


def _from_to(low: str, _today: datetime.date) -> str | None:
    """How long from one clock time to the next, over midnight when the second is earlier."""
    found = _FROM_TO.search(low) if _HOW_LONG.search(low) else None
    if not found:
        return None
    start, end = _minutes(found.groups()[:4]), _minutes(found.groups()[5:9])
    if not start or not end or len(figures(re.sub(r"[:.](?=\d{2})", " ", low))) != len(figures(re.sub(r"[:.](?=\d{2})", " ", found[0]))):
        return None
    if bool(start[1] == "12") != bool(end[1] == "12") and "24" not in (start[1], end[1]):
        return None  # "from 9 to 5pm": which nine is a guess
    over = end[0] <= start[0]
    long = (end[0] - start[0]) % 1440 or 1440
    return f"**{lasting(long)}**, from {_clock_said(*start)} to {_clock_said(*end)}{' the next day' if over else ''}."


def answer(low: str, today: datetime.date) -> str | None:
    if not re.search(r"\d|\b(?:noon|midday|midnight)\b", low):
        return None
    for reader in (_zone, _shifted, _from_to, _ages):
        if made := reader(low, today):
            return made
    return None
