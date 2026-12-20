"""The habits of the notes on an agenda (L-chat-942): a recurring line is shown under "Usually", never counted as a dated
item, and a free-or-busy answer compares the part of the day asked with the times of the items.

Moved out of `composer_plan` (`_habit_events`): that file imports this one, so it reaches `composer_plan` lazily.
"""

from __future__ import annotations

import re
from datetime import date

from tessellate.ai import recognise, recognise_questions, study
from tessellate.ai.composer_study import Ctx
from tessellate.core.lazyre import lazy_compile

_WEEKDAYS = ("mon", "tues", "wednes", "thurs", "fri", "satur", "sun")


def events(ctx: Ctx, day: date) -> list:
    """The habits of the notes ("Gym on Monday, Wednesday and Friday at 7am", "every Tuesday") that fall on `day`,
    for a question about that one day: a habit is no deadline in a week's list, but it is on its days (W8 B14)."""
    from tessellate.ai.composer_plan import Event, _dated_lines, _plain  # noqa: PLC0415

    name = re.compile(rf"\b{_WEEKDAYS[day.weekday()]}day|\bevery (?:other )?day\b|\bdaily\b", re.I)
    out: list[Event] = []
    for note in ctx.notes[:400]:
        content = str(note.get("content") or "")
        if not recognise_questions.dated_sentence(content):
            continue
        title = study.title_of(content)
        for sentence in _dated_lines(content):
            if recognise_questions.names_one_week(sentence) or not recognise.recurring_schedule(sentence) or recognise_questions.logged_day(sentence, title):
                continue
            text = _plain(sentence)
            if name.search(sentence) and 3 <= len(text) <= 160:
                #: A habit, never a dated note: no "Remind me about Gym plan on 18 December" chip (L-chat-473).
                out.append(Event(day, text, "habit", note.get("id"), title))
    return out


def add(ctx: Ctx, found: list, start: date, end: date) -> list:
    """The events of a one-day question with that day's habits, none twice."""
    seen = {e.text for e in found}
    return [*found, *(h for h in events(ctx, start) if h.text not in seen)] if start == end else found


def clashing(found: list, text: str, yes_no: bool) -> tuple[list, list, list]:
    """(the dated items, the habits, the dated items that clash with the part of the day a yes or no question names)."""
    dated, usual = split(found)
    hours = asked_hours(text) if yes_no else None
    return dated, usual, [e for e in dated if hours is None or clashes(e.text, hours)]


def split(found: list) -> tuple[list, list]:
    """The dated items and the habits among an agenda's events."""
    return [e for e in found if e.kind != "habit"], [e for e in found if e.kind == "habit"]


def usual_lines(usual: list) -> list[str]:
    """The habits of the day under their own heading, after the dated items."""
    return ["", "**Usually**", *(e.line() for e in usual)] if usual else []


def only_usual(span: str, usual: list) -> str:
    """A day with nothing dated that has habits: said so, then the habits."""
    return "\n".join([f"Nothing is dated {span[:1].lower()}{span[1:]}.", *usual_lines(usual)])


_PARTS = (
    (lazy_compile(r"\b(?:night|tonight|evening)\b", re.I), (17, 24)),
    (lazy_compile(r"\bmorning\b", re.I), (0, 12)),
    (lazy_compile(r"\bafternoon\b", re.I), (12, 18)),
)
_CLOCK = lazy_compile(r"\b(?P<h>\d{1,2})(?::(?P<m>\d\d))?\s*(?P<ap>am|pm)\b", re.I)


def asked_hours(text: str) -> tuple[int, int] | None:
    """The hours of the part of the day a question names ("thursday night" is 17 to 24), None when it names none."""
    return next((hours for pattern, hours in _PARTS if pattern.search(text or "")), None)


def clashes(item_text: str, hours: tuple[int, int]) -> bool:
    """Whether a dated item can fall in `hours`: one with a clock time only inside them, one with none (all day) always."""
    found = _CLOCK.search(item_text or "")
    if not found:
        return True
    hour = int(found["h"]) % 12 + (12 if found["ap"].lower() == "pm" else 0)
    return hours[0] <= hour < hours[1]
