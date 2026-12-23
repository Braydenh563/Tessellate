"""How a due time is said back: the clock, "in 45 minutes", the day, and whether a time is ahead.

Moved out of `commands.py` for its size cap; `commands` imports every name here, so
`commands.reminder_when` and the rest still work."""

from __future__ import annotations

from datetime import datetime

from tessellate.core.calendar_words import day_said, localised_days


def _when_words(due: datetime) -> str:
    return localised_days(f"{due.strftime('%a')} {due.day} {due.strftime('%b')} at {due.strftime('%H:%M')}")


def _clock(due: datetime) -> str:
    """"9am", "9:30am", "noon", "midnight", "5pm", "12:39pm": the hour as
    people say it, always with its half of the day, so a card never mixes
    "at 9" with "at 3pm" (L-chat-25)."""
    hour, minute = due.hour, due.minute
    if minute == 0 and hour in (0, 12):
        return "midnight" if hour == 0 else "noon"
    said = str(hour % 12 or 12) + (f":{minute:02d}" if minute else "")
    return said + ("pm" if hour >= 12 else "am")


def _how_soon(due: datetime, now: datetime) -> str:
    """"in 45 minutes", "in an hour", "in about 2 hours": a time within three
    hours said by how soon it is (audit 1029 C47), else ""."""
    #: Both read as wall-clock time, as the day test below them is.
    minutes = round((due.replace(tzinfo=None) - now.replace(tzinfo=None)).total_seconds() / 60)
    if not 0 < minutes <= 180:
        return ""
    if minutes < 60:
        return f"in {minutes} minute{'' if minutes == 1 else 's'}"
    hours = round(minutes / 60)
    about = "" if minutes % 60 == 0 else "about "
    return f"in {about}{'an hour' if hours == 1 else f'{hours} hours'}"


def reminder_when(due: datetime, now: datetime, default_clock: bool = False) -> str:
    """When, said against today (INBOX 734): "today at 5pm", "tomorrow at
    9", "on Friday at 9", "on 21 October at 9". A clock the person did not
    say is named as the default: "on Tuesday at 9am (the default)" (audit
    1031 C41)."""
    soon = _how_soon(due, now)
    if soon:
        return f"{soon}, at {_clock(due)}"
    clock = _clock(due)
    if default_clock:
        clock = f"{clock} (the default)"
    days = (due.date() - now.date()).days
    if days == 0:
        day = "today"
    elif days == 1:
        day = "tomorrow"
    elif 1 < days < 7:
        day = f"on {due.strftime('%A')}"
    else:
        day = f"on {day_said(due, now)}"
    return f"{day} at {clock}"


def _ahead(due: datetime, now: datetime) -> bool:
    """A time said that has not gone by: one that has ("tonight at 8", said at
    ten) is asked again rather than set in the past, which the store refuses."""
    try:
        return due > now
    except TypeError:  # a naive time against an aware clock: not judged here
        return True
