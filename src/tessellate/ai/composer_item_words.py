"""A reminder said as a reminder (L-chat-735): the sentence templates name a source by its kind and a reminder carries a
day it is due, never a day it was written. "Sam comes up once: Book golf lesson with Sam. It's the only note that
names Sam." and "First mentioned 22 November, last 1 January 2027" (a due date read as a writing date) said both wrong."""

from __future__ import annotations

import re
from datetime import date


def noun(view) -> str:  # noqa: ANN001
    """What a source is called in a sentence: "reminder" or "note"."""
    return "reminder" if getattr(view, "kind", "note") == "reminder" else "note"


def as_kind(line: str, view) -> str:  # noqa: ANN001
    """`line` with its one "note" said as the view's kind: "It's the only reminder that names Sam."."""
    return re.sub(r"\bnote\b", "reminder", line, count=1) if noun(view) == "reminder" else line


def due_tail(view, today: date, day) -> str:  # noqa: ANN001
    """", due 23 December" after a reminder's own words, or "" for anything else; `day` says a day."""
    due = getattr(view, "due", None)
    return f", due {day(due, today)}" if due else ""


def due_span(views: list, today: date, day) -> str:  # noqa: ANN001
    """"due 21 to 23 December" for views that are all reminders, else ""."""
    days = sorted(v.due for v in views if getattr(v, "due", None))
    if not days or len(days) != len(views):
        return ""
    first, last = days[0], days[-1]
    if first == last:
        return f"due {day(first, today)}"
    return f"due {first.day} to {day(last, today)}" if (first.year, first.month) == (last.year, last.month) else f"due {day(first, today)} to {day(last, today)}"


def who_once(view, name: str, fact: str, today: date, day) -> str:  # noqa: ANN001
    """"Sam comes up once, due 1 January: Book golf lesson with Sam." for a reminder, or "" for a note."""
    due = getattr(view, "due", None)
    return f"{name} comes up once, due {day(due, today)}: {fact}." if due else ""
