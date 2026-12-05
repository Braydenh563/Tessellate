"""An open goal's target day on the agenda (L-chat-281): "what's due this week" and "what's
overdue" list it beside the reminders and the notes' dated sentences, said as a goal.

Only a goal (not a list) that is not achieved and has a target day counts; the goal's own
title is the line, so the agenda says the same words the Goals tab does."""

from __future__ import annotations

from datetime import date, datetime


def _day(text: object) -> date | None:
    try:
        return datetime.strptime(str(text or ""), "%Y-%m-%d").date()
    except ValueError:
        return None


def open_days(goals: list[dict]) -> list[tuple[date, str]]:
    """`(target day, title)` for each open goal that has a target day, soonest first."""
    found = [(d, str(g.get("title") or "").strip()) for g in goals or [] if g.get("kind") == "goal" and not g.get("done_at") and (d := _day(g.get("target_date")))]
    return sorted(f for f in found if f[1])


def days(goals: list[dict], today: date, start: date, end: date) -> tuple[list[tuple[date, str]], list[tuple[date, str]]]:
    """`(coming, overdue)` as `(day, title)`: the days in [start, end] from today on, and those before `today`."""
    found = open_days(goals)
    return [f for f in found if f[0] >= today and start <= f[0] <= end], [f for f in found if f[0] < today]
