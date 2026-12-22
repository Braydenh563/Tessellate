"""One part of a day asked about ("what's on tomorrow morning"): the day's items split by the clock.

A morning was read as no window at all, so the answer was "Nothing is planned for tomorrow" beside
two reminders (audit 1222 b1). A part is answered from the day's own list: what falls in it, what
has no time, and, where the part is empty, what the rest of the day holds."""

from __future__ import annotations

from datetime import datetime, time

from tessellate.ai import realise, recognise

#: First and last minute of each part; an evening overlaps the end of the afternoon, as people say it.
_HOURS = {"morning": (0, 12 * 60 - 1), "afternoon": (12 * 60, 18 * 60 - 1), "evening": (17 * 60, 24 * 60 - 1), "night": (18 * 60, 24 * 60 - 1)}


def _minute(ev, now: datetime) -> int | None:  # noqa: ANN001
    """The minute of the day an item falls at: a reminder's own, or the clock its line says."""
    if ev.minute < UNTIMED:
        return ev.minute
    said = next((s.value for s in recognise.recognise(ev.text, now=now, tense="future") if s.kind in ("time", "datetime")), None)
    return said.hour * 60 + said.minute if isinstance(said, (time, datetime)) else None


#: `Event.minute` of an item with no time: after every timed one.
UNTIMED = 24 * 60


def split(found: list, part: str, now: datetime) -> tuple[list, list, list]:
    """The day's items in the part asked, those with no time, and the rest."""
    first, last = _HOURS[part]
    inside, untimed, rest = [], [], []
    for ev in found:
        at = _minute(ev, now)
        (untimed if at is None else inside if first <= at <= last else rest).append(ev)
    return inside, untimed, rest


def said(day: str, part: str) -> str:
    """"tomorrow morning", "this evening", "tonight", "Friday 25 December in the afternoon"."""
    if day == "today":
        return "tonight" if part == "night" else f"this {part}"
    return f"{day} {part}" if day == "tomorrow" else f"the {part} of {day}"


def lines(found: list, part: str, when: str, now: datetime) -> list[str]:
    """The answer for one part of a day whose items are `found`."""
    inside, untimed, rest = split(found, part, now)
    out = [f"{realise.counted(len(inside), 'dated item').capitalize()} for {when}:", "", *(e.line() for e in inside)] if inside else [realise.nothing_planned(when)]
    if untimed:
        out += ["", "That day, with no time given:", "", *(e.line() for e in untimed)]
    if rest and not inside:
        out += ["", "At other times that day:", "", *(e.line() for e in rest)]
    return out
