"""A yes/no ask about an event in a window ("is the plumber coming this week") is answered Yes or Not (R9-7):
the event's own date from the answer, against the window the question names. Never guessed: with no date in
the answer's first line, or no window in the question, the answer is left as it is."""

from __future__ import annotations

import re
from datetime import date, timedelta

from tessellate.ai import composer_ahead, recognise
from tessellate.ai import recognise_questions, recognise_windows
from tessellate.core.calendar_words import MONTHS, WEEKDAYS



_NAMED = frozenset((*WEEKDAYS, *MONTHS))


def _month_end(day: date) -> date:
    return (day.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)


def _window(phrase: str, today: date) -> tuple[date, date]:
    """The first and last day the phrase names."""
    monday = recognise_windows.week_bounds(today)[0]
    saturday = monday + timedelta(days=5)
    next_month = _month_end(today) + timedelta(days=1)
    if phrase.split()[-1].lower() in recognise_questions._WINDOW_DAYS:  # noqa: SLF001
        #: "on Thursday" is the next Thursday on or after today: an event asked about is still to come.
        found = recognise.span(phrase.split()[-1], today, "future")
        return (found[0], found[1]) if found else (today, today)
    return {
        "this week": recognise_windows.week_bounds(today),
        "next week": recognise_windows.week_bounds(today, 1),
        "this weekend": (saturday, saturday + timedelta(days=1)),
        "next weekend": (saturday + timedelta(days=7), saturday + timedelta(days=8)),
        "this month": (today.replace(day=1), _month_end(today)),
        "next month": (next_month, _month_end(next_month)),
        "today": (today, today),
        "tonight": (today, today),
        "tomorrow": (today + timedelta(days=1), today + timedelta(days=1)),
    }[phrase]


#: Where a line came from and when it was written, which is no day of the event ("written on 14 November", "your note of 1 December").
_WRITTEN = re.compile(r"(\bwritten\b[^.\n]*|\b[Nn]otes? (?:of|from) [^.,\n]*)")


def _spelled(text: str, today: date) -> str:
    """`text` with the event's days in full and a note's own day as it stood: read as one to come, "1 December" was next year's."""
    return "".join(p if i % 2 else composer_ahead.long_form(p, today) if p.strip() else p for i, p in enumerate(_WRITTEN.split(text)))


def verdict(question: str, text: str, today: date) -> str:
    """`text` with "Yes, " or "Not <window>: " before it, or as it was."""
    said = recognise_questions.event_window_asked(question)
    day = composer_ahead.date_in(_WRITTEN.sub(" ", text.split("\n", 1)[0]), today) if said else None
    if day is None:
        return text
    first, last = _window(said, today)
    text = _spelled(text, today)
    if first <= day <= last:
        #: A weekday or a month starts the sentence with its capital ("Yes, Tuesday 10 November at 2pm").
        return f"Yes, {text if text.split(None, 1)[0].strip(',.') in _NAMED else text[:1].lower() + text[1:]}"
    return f"No, not {said}. {text}"


def apply(question: str, reply: dict | None, today: date) -> dict | None:
    """The digest reply with its text led by the verdict."""
    if not reply or not reply.get("text"):
        return reply
    text = verdict(question, reply["text"], today)
    return reply if text == reply["text"] else {**reply, "text": text, "parts": [("template", text)]}


#: Words that make "are we meeting on Tuesday" a question about the day, not about a named thing.
_GENERIC = frozenset("are we am i will do have has got is there be an a the any to go attend meeting meetings meet meeting call calls sync catch up catch-up going".split())
_MEETING = re.compile(r"\b(?:meeting|sync|call|catch-?up|stand-?up|1:1|interview)s?\b", re.I)


def day_question(question: str) -> str:
    """"are we meeting on Tuesday" asks of the day, so it is read as "what is on Tuesday"; "" when the question
    names a thing (a person, a place) or has no window."""
    said = recognise_questions.event_window_asked(question)
    if not said or not recognise_questions.EVENT_LEAD or not _MEETING.search(question):
        return ""
    core = re.findall(r"[a-z0-9:'-]+", recognise_questions.without_event_window_tail(question).lower())
    if any(word not in _GENERIC for word in core):
        return ""
    return f"what is {said}" if said.startswith("on ") else f"what is on {said}"


def answer(question: str, run, today: date) -> dict | None:  # noqa: ANN001
    """`run(question)` led by its verdict. A meeting ask with no named thing is declined here: the plan lists the
    day and leads it with a verdict (`lead`)."""
    return None if day_question(question) else apply(question, run(question), today)


def lead(question: str, text: str) -> str:
    """"Yes." when the day's list holds a meeting, else "No <the word asked> is written for <window>."."""
    #: Its rows, not its prose: "Nothing is planned. Coming up after that: Harbour sync" holds no meeting that day.
    if any(_MEETING.search(row) for row in text.split("\n") if row.startswith("- ")):
        return "Yes."
    asked = _MEETING.search(question)
    # Name the word asked ("No call is written"), with "meetings" and "interviews" said once.
    noun = asked.group(0).lower().removesuffix("s") if asked else "meeting"
    return f"No {noun} is written for {recognise_questions.event_window_asked(question).removeprefix('on ')}."
