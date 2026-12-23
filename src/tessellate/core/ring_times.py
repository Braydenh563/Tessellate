"""When a reminder rings: the person's own default time, snooze length and quiet hours (L-general-4740).

Three preferences, read here by everything on the server that needs one, so nine
o'clock and ten minutes are each said once. The page's twin is `presetDate`'s own
(frontend/js/shell-reminders.js), read from the same preferences.

Quiet hours hold a ring; they never move a reminder. One that falls due inside them
is announced when they end, and an alarm (`kind` "alarm", the Clock's) rings anyway:
a wake-up set for six is the one thing a night must not hold.
"""

from __future__ import annotations

import re
import sys
from datetime import date, datetime, time, timedelta

from tessellate.core import calendar_words, clock

DEFAULT_TIME = calendar_words.DAY_CLOCK.strftime("%H:%M")
DEFAULT_SNOOZE = 10
#: The lengths Settings offers, in minutes. An hour and tomorrow are always beside it.
SNOOZE_CHOICES = (5, 10, 15, 20, 30, 45)

_CLOCK = r"(?:[01]\d|2[0-3]):[0-5]\d"
#: "" is unset: nine o'clock, or the hour Adapt to me learned.
TIME_PATTERN = rf"^(?:{_CLOCK})?$"
#: "22:00-07:00", or "" for none.
QUIET_PATTERN = rf"^(?:{_CLOCK}-{_CLOCK})?$"
_QUIET = re.compile(rf"^({_CLOCK})-({_CLOCK})$")


def _config():  # noqa: ANN202
    """The running app's settings, without importing the app to ask (`config.loaded_user_now`)."""
    deps = sys.modules.get("tessellate.core.deps")
    return deps.peek_config() if deps else None


def _get(key: str):  # noqa: ANN202
    config = _config()
    return config.get_preference(key, None) if config is not None else None


def default_clock() -> str:
    """The time a reminder with a day and no time rings at, as "09:00"."""
    said = str(_get("reminder_time") or "")
    return said if re.fullmatch(_CLOCK, said) else DEFAULT_TIME


def default_time() -> time:
    return time.fromisoformat(default_clock())


calendar_words.usual_clock[0] = default_time


def snooze_minutes() -> int:
    try:
        minutes = int(_get("snooze_minutes") or DEFAULT_SNOOZE)
    except (TypeError, ValueError):
        return DEFAULT_SNOOZE
    return minutes if minutes in SNOOZE_CHOICES else DEFAULT_SNOOZE


def snooze() -> timedelta:
    return timedelta(minutes=snooze_minutes())


def end_of_quiet(quiet: str, local: datetime) -> datetime | None:
    """When the quiet hours `local` is inside end, on the same clock; None outside them."""
    found = _QUIET.match(quiet or "")
    if not found:
        return None
    start, end = (time.fromisoformat(part) for part in found.groups())
    now = local.time().replace(second=0, microsecond=0)
    inside = start <= now < end if start < end else (now >= start or now < end) if start > end else False
    if not inside:
        return None
    day = local.date() + timedelta(days=1 if now >= end else 0)
    return datetime.combine(day, end, tzinfo=local.tzinfo)


def quiet_length() -> timedelta:
    """How long the quiet hours last: what a held reminder may be late by and still be announced."""
    found = _QUIET.match(str(_get("quiet_hours") or ""))
    if not found:
        return timedelta(0)
    start, end = (datetime.combine(date.min, time.fromisoformat(part)) for part in found.groups())
    return (end - start) % timedelta(days=1)


def quiet_until(now: datetime) -> datetime | None:
    """`now` is naive UTC, as is the answer: when the ringing may start again, None when it may now."""
    from tessellate.core.config import on_users_clock

    quiet = str(_get("quiet_hours") or "")
    if not quiet:
        return None
    end = end_of_quiet(quiet, on_users_clock(_config(), clock.aware_utc(now)))
    return clock.naive_utc(end) if end else None


def rings_through(reminder) -> bool:  # noqa: ANN001  # a Reminder row
    """An alarm: marked as one, or named as the Clock named them before the mark."""
    return getattr(reminder, "kind", None) == "alarm" or getattr(reminder, "text", "") == "Alarm"
