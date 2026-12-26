"""An event's words read into a start and an end (L-general-4712): "from 9am to 11am", "9-11am", "2pm till 4",
"for 2 hours", "all day friday", "30 dec to 2 jan". The reminder reader takes one time, so an event said with two
was saved at the hour pressed with the words left in its name.

The dates and clocks are still `recognise`'s: this module only finds which of them is the end, hands the rest to
`parse_reminder_text`, and says both back with the spans the chips are drawn from.
"""

from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta

from tessellate.ai import recognise as rec
from tessellate.ai import recognise_reminders as reminders
from tessellate.ai.event_times import DAY_ENDS
from tessellate.ai.recognise_days import window_opens
from tessellate.core.lazyre import lazy_compile

_CLOCK = r"(?:\d{1,2}(?:[:.][0-5]\d)?\s?(?:[ap]\.?m\b\.?)?|noon|midday|midnight)"
_WINDOW = lazy_compile(rf"(?<![\w:.,/-])(?:(?P<lead>from|between|at)\s+)?(?P<a>{_CLOCK})\s?(?:-|\u2013|to|until|till|til|and)\s?(?P<b>{_CLOCK})(?![\w:/%])", re.I)
_ALL_DAY = lazy_compile(r"\b(?:all[ -]day|the whole day|whole day)\b(?:\s+(?:on|event)\b)?", re.I)
_FOR = lazy_compile(r"\b(?:for|lasting)\s+(?:about\s+)?\Z", re.I)
_JOIN = lazy_compile(r"\s*(?:-|\u2013|to|until|till|through)\s*", re.I)
_LEAD = lazy_compile(r"\b(?:from|between|on)\s+\Z", re.I)
_WEEKDAYS = lazy_compile(r"(?:mon|tue|wed|thu|fri|sat|sun)[a-z]*\s*(?:-|\u2013|to|until|till|through)\s*(?:mon|tue|wed|thu|fri|sat|sun)[a-z]*", re.I)
_NAMED = {"noon": (12, 0), "midday": (12, 0), "midnight": (0, 0)}


def _clock(said: str) -> tuple[int, int, str]:
    """(hour, minute, "a" | "p" | "") of a clock's words; a 24-hour or named one is settled."""
    low = said.strip().lower()
    if low in _NAMED:
        return (*_NAMED[low], "24")
    hour, minute, half = re.match(r"(\d{1,2})(?:[:.](\d\d))?\s?([ap])?", low).groups()
    return int(hour), int(minute or 0), half or ("24" if int(hour) > 12 or int(hour) == 0 else "")


def _of_day(hour: int, minute: int, half: str) -> time | None:
    if half in ("a", "p"):
        if not 1 <= hour <= 12:
            return None
        hour = hour % 12 + (12 if half == "p" else 0)
    return time(hour, minute) if hour < 24 else None


def _ends(start: time, hour: int, minute: int, half: str) -> time | None:
    """The end's clock: as said, or for a bare hour the first one after the start ("2pm till 4" is 4pm)."""
    if half or hour > 12:
        return _of_day(hour, minute, half)
    either = [time(hour % 12, minute), time(hour % 12 + 12, minute)]
    return next((t for t in either if t > start), either[0])


def _are_clocks(text: str, found: re.Match, a: tuple, b: tuple) -> bool:
    """Whether two figures with a joint are hours: "3 and 4" and a bare "3 to 4" are not."""
    lead = (found["lead"] or "").lower()
    if text[found.end("a"):found.start("b")].strip().lower() == "and" and lead != "between":
        return False
    return max(a[0], b[0]) <= 23 and bool(lead or a[2] or b[2] or re.search(r"[:.]\d", found["a"] + found["b"]))


def _opening(found: re.Match, a: tuple, b: tuple) -> str:
    """The start as the reminder reader takes it: "9am", or a bare hour with the half of the day its end gives it."""
    if a[2]:
        return found["a"].strip()
    half = window_opens(str(a[0]), str(b[0]), b[2] + "m") if b[2] in ("a", "p") else ""
    return f"{a[0]}:{a[1]:02d}{half[:1] + 'm' if half else ''}"


def _window(text: str, taken: list) -> tuple[re.Match, str, tuple[int, int, str]] | None:
    """The clock window in the words, its start as the reader takes it ("9am") and its end; None when the figures are not clocks."""
    for found in _WINDOW.finditer(text):
        if any(s.start < found.end("b") and found.start("a") < s.end for s in taken):
            continue  # "3 to 7 march" is days
        a, b = _clock(found["a"]), _clock(found["b"])
        if _are_clocks(text, found, a, b):
            return found, _opening(found, a, b), b
    return None


def _days(text: str, spans: list, now: datetime) -> rec.Span | None:
    """The days an event runs over, as one span ("30 dec to 2 jan", "wed to sat", "from 3 to 7 march")."""
    for s in spans:
        if s.kind == "range" and s.value[2] != "time":
            return s
    dated = [s for s in spans if s.kind == "date"]
    for one, two in zip(dated, dated[1:]):
        if _JOIN.fullmatch(text[one.end:two.start]) and one.value < two.value:
            return rec.Span("range", text[one.start:two.end], one.start, two.end, (one.value, two.value, "day"), "")
    if found := _WEEKDAYS.search(text):
        read = next((s for s in rec.recognise(f"from {found[0]}", now=now, tense="future") if s.kind == "range" and not s.rank), None)
        return read and rec.Span("range", found[0], found.start(), found.end(), read.value, "")
    return None


def _led(text: str, start: int) -> int:
    """Where the joining word before `start` begins ("from", "for"): its words leave the name with the time."""
    found = _LEAD.search(text[:start]) or _FOR.search(text[:start])
    return found.start() if found else start


class _Event:
    """What the words said, filled in by `read`."""

    def __init__(self, text: str, spans: list) -> None:
        self.rest, self.spans = text, spans
        self.length: timedelta | None = None
        self.end: tuple[int, int, str] | None = None
        self.days: tuple[date, date] | None = None
        self.all_day = False

    def take(self, text: str, start: int, end: int, value, kind: str, instead: str = "") -> None:  # noqa: ANN001
        """Those words leave the name, and are one chip in place of the spans they covered."""
        said = text[start:end].strip()
        self.spans = sorted([*(s for s in self.spans if s.end <= start or s.start >= end), rec.Span(kind, said, start, end, value, said)], key=lambda s: s.start)
        #: Blanked to the same length, so the other spans' places stay true.
        self.rest = self.rest[:start] + instead.ljust(end - start)[: max(end - start, len(instead))] + self.rest[end:]


def _length(event: _Event, text: str) -> None:
    for s in event.spans:
        if s.kind == "duration" and (lead := _FOR.search(text[:s.start])):
            event.length = s.value
            event.take(text, lead.start(), s.end, s.value, "duration")
            return


def read(text: str, now: datetime, *, locale: str | None = None, known: dict | None = None) -> tuple[dict, list]:
    """An event's slots and its spans: `text`, `due_at`, `end_at`, `all_day`, `day_said`, `clock_said`, and the
    reminder reader's own `ask`, `priority` and `recurring`. `now`'s clock is left out: an event may be earlier
    today, so "at 9" is this morning's."""
    now = now.replace(hour=0, minute=0, second=0, microsecond=0)
    spans = [s for s in rec.recognise(text, now=now, locale=locale, tense="future", known=known, bare_hours=True) if s.rank == 0]
    event = _Event(text, spans)
    if days := _days(text, spans, now):
        event.days = days.value[:2]
        event.take(text, _led(text, days.start), days.end, days.value, "range")
    if whole := _ALL_DAY.search(text):
        event.all_day = True
        event.take(text, whole.start(), whole.end(), (now.date(), now.date(), "day"), "range")
    _length(event, text)
    if event.length is None and not event.all_day and (window := _window(text, [s for s in event.spans if s.kind in ("range", "date") and not (s.kind == "range" and s.value[2] == "time")])):
        found, start, event.end = window
        clock = _of_day(*_clock(start)) or time(9)
        event.take(text, found.start(), found.end(), (clock, _ends(clock, *event.end) or clock, "time"), "range")
        event.rest = f"{event.rest} at {start}"
    return _slots(event, now, locale, known), event.spans


def _slots(event: _Event, now: datetime, locale: str | None, known: dict | None) -> dict:
    rest = " ".join(event.rest.split())
    parsed = reminders.parse_reminder_text(rest, now, locale=locale, known=known) or {"text": rec.strip_lead(rest) or rest, "due_at": None}
    start = parsed["due_at"]
    said = {s.kind for s in rec.recognise(rest, now=now, locale=locale, tense="future", known=known, bare_hours=True) if s.rank == 0}
    clock_said = event.end is not None or start is not None and not parsed.get("clock_unsaid")
    if start is not None:
        start = start.replace(tzinfo=None)
    if event.days:
        start = datetime.combine(event.days[0], start.time() if start and clock_said else time(9))
    slots = {**parsed, "due_at": start, "end_at": None, "all_day": False, "clock_said": clock_said,
             "day_said": bool(event.days or said & {"date", "datetime", "recurrence"})}
    slots.pop("clock_unsaid", None)
    if start is None:
        slots.update(all_day=event.all_day, **({"length": int(event.length.total_seconds() // 60)} if event.length else {}))
        return slots
    slots.update(_end(event, start, clock_said))
    return slots


def _end(event: _Event, start: datetime, clock_said: bool) -> dict:
    """The end the words give, and whether they give whole days."""
    whole = datetime.combine(start.date(), time())
    if event.days and not clock_said:
        return {"due_at": whole, "end_at": datetime.combine(event.days[1], DAY_ENDS), "all_day": True}
    if event.all_day or event.length and event.length >= timedelta(days=1) and not clock_said and not event.length.seconds:
        last = start.date() + (event.length - timedelta(days=1) if event.length and event.length.days else timedelta())
        return {"due_at": whole, "end_at": datetime.combine(last, DAY_ENDS), "all_day": True}
    if event.length:
        return {"end_at": start + event.length}
    if event.end is None:
        return {}
    clock = _ends(start.time(), *event.end)
    if clock is None:
        return {}
    last = event.days[1] if event.days else start.date() + timedelta(days=0 if clock > start.time() else 1)
    return {"end_at": datetime.combine(last, clock)}
