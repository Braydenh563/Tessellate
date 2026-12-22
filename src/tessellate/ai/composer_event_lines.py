"""How an answer says a reminder's time when it is an event or repeats (L-general-4719, 4720): an event's start and end,
its whole days, and each day a repeat falls on. The rows are `chat_loaders._reminders`'s, on the person's clock."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, datetime, time, timedelta

from tessellate.ai import clock_words, event_times, realise
from tessellate.ai.recognise_repeats import rule_words

#: A repeat on more days than this in the window asked about is said once, with how often.
EACH_DAY = 3


def is_event(r: dict) -> bool:
    return r.get("kind") == "event"


def noun(r: dict) -> str:
    return "event" if is_event(r) else "reminder"


def _clock(at: datetime, end: datetime | None) -> str:
    """"9am to 12pm", "from 8pm to Sat 2 Jan, 9am", "all day": the hours of an event, or a reminder's one time."""
    if end is None or end <= at and not event_times.whole_day(at, end):
        return clock_words.clock_time(at)
    last = event_times.last_day(at, end)
    if event_times.whole_day(at, end):
        return "all day" if last == at.date() else f"until {realise.say_day(last)}"
    until = clock_words.clock_time(end)
    return f"{clock_words.clock_time(at)} to {until}" if last == at.date() else f"{clock_words.clock_time(at)} to {realise.say_day(last)}, {until}"


def when(r: dict, day: str) -> str:
    """The whole of an event's time after its day is named: "Tuesday 29 December, 9am to 12pm", "from Wednesday 30 December to Saturday 2 January"."""
    at, end = r["due_at"], r.get("end_at")
    if not is_event(r) or not end:
        return f"{day} at {clock_words.clock_time(at)}"
    if event_times.whole_day(at, end) and event_times.last_day(at, end) > at.date():
        return f"from {day} to {realise.say_day(event_times.last_day(at, end))}"
    return f"{day}, {_clock(at, end)}"


def when_line(r: dict, day: str) -> str:
    """The one sentence for "when is the conference" of an event."""
    what, place = str(r.get("text") or "").strip(), str(r.get("location") or "").strip()
    if day.startswith(("Today", "Tomorrow")):
        day, joint = day[0].lower() + day[1:], ""
    else:
        joint = "on "
    said = when(r, day)
    return f"{what} is {'' if said.startswith('from ') else joint}{said}{f', at {place}' if place else ''}."


def _tail(r: dict, at: datetime, end: datetime | None, often: str) -> str:
    place = str(r.get("location") or "").strip() if is_event(r) else ""
    return ", ".join(filter(None, (_clock(at, end if is_event(r) else None), often, f"at {place}" if place else "")))


def times(r: dict, start: date, end: date, now: datetime) -> Iterator[tuple[datetime, str, bool]]:
    """Each time to say of one reminder for the days asked about: when, the words after its name, and whether it is the
    stored one (the only one Done and Snooze act on). The stored time comes first, in the window or not."""
    due, till = r["due_at"].replace(tzinfo=None), r.get("end_at") if is_event(r) else None
    now = now.replace(tzinfo=None)
    rule = str(r.get("recurring") or "none")
    window = (datetime.combine(start, time()), datetime.combine(end, time(23, 59, 59)))
    more = event_times.coming(rule, due, till, window, now, r.get("repeat_day"))
    own = start <= due.date() <= end
    if len(more) + own > EACH_DAY:
        often = rule_words(rule)
        if own:
            more = []
        yield (due, _tail(r, due, till, often if own else ""), True)
        yield from ((at, _tail(r, at, stop, often), False) for at, stop in more[:1])
        return
    if till and due < window[0] <= till and now <= till:
        #: Begun already and still on: it is on the first day asked about, not overdue.
        yield (max(window[0], datetime.combine(due.date() + timedelta(days=1), time())), _tail(r, due, till, ""), True)
    else:
        yield (due, _tail(r, due, till, ""), True)
    yield from ((at, _tail(r, at, stop, ""), False) for at, stop in more)
