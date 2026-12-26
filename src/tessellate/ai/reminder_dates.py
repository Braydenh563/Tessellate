"""A reminder about a dated thing that names no time takes the day from the notes (L-chat-342): "remind me about the
exam the day before" asked "when's good?" while the Uni note holds the exam's date. The ask names the day found and
its note, and the reply (a time on that day) fills the reminder as any other reply does (`reading._follow_slot`)."""

from __future__ import annotations

import re
from datetime import datetime, time, timedelta

from tessellate.ai.realise import say_day
from tessellate.ai import composer_plan as plan
from tessellate.ai import recognise_questions
from tessellate.ai.composer_study import Ctx
from tessellate.core.lazyre import lazy_compile

_NOISE = lazy_compile(r"^(?:remind me|set a reminder|a reminder)\s*(?:to |about |for |of )?|['’]s\b|[^\w\s]", re.I)
_ENDS_ON_ITS_VERB = lazy_compile(r"\b(?:expires?|ends?|starts?|begins?|opens?|closes?|leaves?|arrives?|lands?|finish(?:es)?|runs? out)$", re.I)


def ask_line(notes: list[dict], question: str, subject: str, now: datetime) -> str | None:
    """The question that names the day the notes give for `subject`, or None when they give none."""
    today = now.date()
    apart = recognise_questions.span_apart(question)
    eve = re.search(r"\bthe (morning|evening|night)(?: before| of)\b", question, re.I)
    subject = re.sub(r"\bthe (?:morning|evening|night) of\b", " ", subject.replace(apart[2], " ") if apart else subject, flags=re.I).strip()
    wanted = plan._stems(_NOISE.sub(" ", subject))  # noqa: SLF001
    wanted -= plan._FILLER_STEMS  # noqa: SLF001
    if not wanted:
        return None
    found, _overdue = plan.events(Ctx(question=question, notes=notes, now=now, reminders=[]), today, today + timedelta(days=730))
    event = plan.event_fit.counting_down_to(found, wanted, today)  # noqa: SLF001
    if event is None:
        return None
    day = recognise_questions.day_apart(question, datetime.combine(event.day, time())).date() if apart else event.day
    if day < today:
        return None
    where = f" (your {event.title} note)" if event.title else ""
    said = plan._long(day)  # noqa: SLF001
    name = subject.strip().rstrip(".") or "It"
    on = "on" if _ENDS_ON_ITS_VERB.search(name) else "is"  # "My passport expires on Sunday", "The exam is Tuesday"
    return f"{name[:1].upper()}{name[1:]} {on} {plan._long(event.day)}{where}. What time on {said}, for example “{say_day(day, weekday=False)} at {'8pm' if eve and eve[1].lower() != 'morning' else '9am'}”?"  # noqa: SLF001
