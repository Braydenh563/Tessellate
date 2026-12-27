"""One count of the reminders that are due, for every surface that says it
(audit 2 G3: the chat greeting, the dashboard digest, the dashboard's line and
its tile gave four counts for the same reminders).

**The rule.** An open reminder is *due today* when its day is today (a time
earlier today is still today), *overdue* when its day is before today, and
*later* otherwise. A done reminder counts as none of them. The dashboard
(`dashboard.js`, `dashDueSummary`) reads the same rule.

**The wording.** "One due today, two overdue"; either half is left out when it
is zero. Nothing due and nothing overdue is "" (the caller says what it says).

**One reminder's time** is said here too, below, when it is an event or repeats (L-general-4719, 4720): an event's
start and end, its whole days, and each day a repeat falls on. Those rows are on the person's clock already
(`chat_loaders._reminders`).
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from tessellate.core import clock, config
from tessellate.ai import clock_words, event_times, realise
from tessellate.ai.recognise_repeats import rule_words


@dataclass(frozen=True)
class Due:
    today: int = 0
    overdue: int = 0
    later: int = 0

    @property
    def now(self) -> int:
        """Reminders that want attention now: today's and the overdue."""
        return self.today + self.overdue


def wall(moment: datetime, now: datetime) -> datetime:
    """A stored moment on `now`'s own clock, as a naive wall time. The day a reminder
    falls on is the person's: read in UTC, an evening in New York counted today's as
    overdue and "due at 6pm" as 11pm. A `now` with no zone is on the rows' own clock."""
    if now.tzinfo is None:
        return clock.naive_utc(moment)
    return clock.aware_utc(moment).astimezone(now.tzinfo).replace(tzinfo=None)


def _get(row, key: str):  # noqa: ANN001, ANN202
    return row.get(key) if isinstance(row, dict) else getattr(row, key, None)


def day_of(row, now: datetime) -> date | None:  # noqa: ANN001
    """The day an open reminder is due, or None for a done one or one with no time."""
    due = _get(row, "due_at")
    if _get(row, "done") or not isinstance(due, datetime):
        return None
    return wall(due, now).date()


def of(rows, now: datetime) -> Due:  # noqa: ANN001
    """The counts for `rows` (reminder objects or dicts) at `now`."""
    today = wall(now, now).date()
    days = [d for r in rows if (d := day_of(r, now)) is not None]
    return Due(today=sum(d == today for d in days), overdue=sum(d < today for d in days), later=sum(d > today for d in days))


def say(due: Due) -> str:
    """"One due today, two overdue", or "" when neither."""
    parts = [f"{realise.count_word(n)} {what}" for n, what in ((due.today, "due today"), (due.overdue, "overdue")) if n]
    return ", ".join(parts).capitalize()


# --- one reminder's time, for an event or a repeat -----------------------------------------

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
    mine, skips = config.loaded_user_now().tzinfo, event_times.skipped(r.get("skip_dates"))
    more = event_times.coming_on(r.get("repeat_zone"), mine, rule, due, till, window, now, r.get("repeat_day"), skips)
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
