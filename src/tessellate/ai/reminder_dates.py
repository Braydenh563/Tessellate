"""A reminder about a dated thing that names no time takes the day from the notes (L-chat-342): "remind me about the
exam the day before" asked "when's good?" while the Uni note holds the exam's date. The ask names the day found and
its note, and the reply (a time on that day) fills the reminder as any other reply does (`reading._follow_slot`)."""

from __future__ import annotations

import re
from datetime import datetime, timedelta

from tessellate.ai import composer_plan as plan
from tessellate.ai.composer_study import Ctx
from tessellate.core.lazyre import lazy_compile

_BEFORE = lazy_compile(r"\b(?:(?P<n>a|an|one|two|three|four|five|six|seven|\d{1,2}) |the )(?P<u>day|days|week|weeks) before\b", re.I)
_SPOKEN = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7}
_NOISE = lazy_compile(r"^(?:remind me|set a reminder|a reminder)\s*(?:to |about |for |of )?|\b(?:the )?(?:day|week) before\b|['’]s\b|[^\w\s]", re.I)


def _offset(question: str) -> timedelta:
    found = _BEFORE.search(question)
    if not found:
        return timedelta(0)
    n = found.group("n")
    count = _SPOKEN.get(n.lower(), 1) if n and not n.isdigit() else int(n or 1)
    return timedelta(days=count * (7 if found.group("u").lower().startswith("week") else 1))


def _event(notes: list[dict], question: str, subject: str, now: datetime):  # noqa: ANN202
    """The dated event `subject` names in the notes, or None; the span words ("a week before") are not part of the subject."""
    wanted = plan._stems(_NOISE.sub(" ", _BEFORE.sub(" ", subject)))  # noqa: SLF001
    wanted -= plan._FILLER_STEMS  # noqa: SLF001
    if not wanted:
        return None
    today = now.date()
    found, _overdue = plan.events(Ctx(question=question, notes=notes, now=now, reminders=[]), today, today + timedelta(days=730))
    return plan._event_counting_down_to(found, wanted, today)  # noqa: SLF001


def dated(parsed: dict, question: str, notes: list[dict], now: datetime) -> dict:
    """A reminder with its clock said and a span ("the day before at 8am"): its day is the event's day less the span, not tomorrow."""
    if not _BEFORE.search(question) or not isinstance(parsed.get("due_at"), datetime) or (event := _event(notes, question, str(parsed.get("said") or parsed.get("text") or ""), now)) is None:
        return parsed
    day = event.day - _offset(question)
    return {**parsed, "due_at": datetime.combine(day, parsed["due_at"].time(), tzinfo=parsed["due_at"].tzinfo)} if day >= now.date() else parsed


def ask_line(notes: list[dict], question: str, subject: str, now: datetime) -> str | None:
    """The question that names the day the notes give for `subject`, or None when they give none."""
    if (event := _event(notes, question, subject, now)) is None:
        return None
    day = event.day - _offset(question)
    where = f" (your {event.title} note)" if event.title else ""
    name = _BEFORE.sub("", subject).strip().rstrip(".") or "It"
    name = f"{name[:1].upper()}{name[1:]}"
    if day < now.date():
        return f"{name} is {plan._long(event.day)}{where}, so that day has already passed. When should I remind you instead?"  # noqa: SLF001
    return f"{name} is {plan._long(event.day)}{where}. What time on {plan._long(day)}, for example “{day.day} {day:%B} at 9am”?"  # noqa: SLF001
