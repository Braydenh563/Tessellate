"""A model's count of the reminders in one window ("3 reminders today", "2 are overdue"), against the rows themselves.

The facts of a reminders turn carry the overdue rows along with the ones asked about, so their total stood as today's:
"You have 3 reminders today" over three overdue and none due (L-chat-7408). The right answer, "none today, but 3 are
overdue", was refused for the same reason. Here each clause that counts a window is held to the rows dated in it.
"""

from __future__ import annotations

import re
from datetime import date, datetime

from tessellate.ai import fact_dates, recognise

_ROW = re.compile(r"^[^\S\n]*(?:[-*•]|\|)\s*(.+)$", re.M)
#: A list cut short says nothing of how many fall on a day.
_CUT = re.compile(r"\band \d+ more\b|\bshowing \d+ of\b", re.I)
_CLAUSE = re.compile(r"[.;!?\n,:]+(?!\d)|\s(?:and|but|while|though|plus|with)\s")
_OVERDUE = re.compile(r"\b(?:overdue|past due|late)\b", re.I)
_NOT_LATE = re.compile(r"\b(?:not|none|isn't|aren't|nothing)\b[^.]*\b(?:overdue|past due|late)\b", re.I)
#: "You have 3 reminders, all due today": the count is the clause's before it.
_ALL_OF_THEM = re.compile(r"^\s*(?:they(?:'re| are) )?(?:all|each|every one)\b", re.I)
#: "Both reminders are this week" says how many there are in all too: the total has its word on it.
_THE_TOTAL = re.compile(r"^\s*(?:both|all|the (?:only )?(?:\w+ )?reminders?)\b", re.I)
_REMINDERS = re.compile(r"\bremind|\bdue\b|\boverdue\b", re.I)


def _window(text: str, today: date) -> tuple[date, date] | None:
    """The days the first time phrase of `text` names, read ahead as a reminder is."""
    for _start, _end, phrase in recognise.find(text):
        if named := recognise.span(phrase, today, "future"):
            return named[0], named[1]
    return None


def _row_days(facts: str, now: datetime) -> list[tuple[date, bool]] | None:
    """Each row's day and whether it is overdue; None when the rows are not all dated, or not all there."""
    if _CUT.search(facts) or not _REMINDERS.search(facts):
        return None
    rows = _ROW.findall(facts)
    head = 2 if len(rows) > 1 and not rows[1].strip(" |:-") else 0
    out = []
    for row in rows[head:]:
        moments = fact_dates._moments(row, now)
        span = None if moments else _window(row, now.date())
        if not moments and not span:
            return None
        day = moments[-1][0].date() if moments else span[0]
        out.append((day, day < now.date() or bool(_OVERDUE.search(row))))
    return out or None


def _held(clause: str, rows: list[tuple[date, bool]], today: date) -> set[str] | None:
    """The counts a clause may say of the window it names, None when it names none."""
    window, late = _window(clause, today), bool(_OVERDUE.search(clause))
    if _NOT_LATE.search(clause) or not (window or late):
        return None
    overdue = sum(is_late for _day, is_late in rows)
    if not window:
        return {str(overdue)}
    start, end = window
    whole = [(day, is_late) for day, is_late in rows if start <= day <= end]
    if late:  # "due today or overdue" is both together; "3 overdue today" the overdue
        return {str(overdue), str(overdue + sum(not is_late for _day, is_late in whole))}
    #: "This week" is said of the whole week or of what is left of it.
    return {str(len(whole)), str(sum(day >= today for day, _late in whole))}


def checked(prose: str, facts: str, now: datetime | None, figures) -> str | None:  # noqa: ANN001
    """`prose` without the clauses that count a window rightly (the total has nothing to say of them), or None when one
    counts it wrongly. `figures` reads a text's figures as (value, noun)."""
    rows = _row_days(facts, now.replace(tzinfo=None)) if now is not None else None
    if rows is None:
        return prose
    kept, before = [], []
    for clause in _CLAUSE.split(prose):
        said = [value for value, noun in figures(clause) if noun in ("reminder", None)]
        counted = said or (before if _ALL_OF_THEM.match(clause) else [])
        held = _held(clause, rows, now.date()) if counted else None
        if held is not None and not set(counted) <= held:
            return None
        if held is None or _THE_TOTAL.match(clause):
            kept.append(clause)
        before = said or before
    return ". ".join(kept)
