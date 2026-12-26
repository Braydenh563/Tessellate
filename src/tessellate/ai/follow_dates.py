"""A day counted from, or moved off, the one the last answer showed (INBOX 1730
F3 f and g, composer audit 2026-11-10).

"remind me the day before", "and a week before that" count from the date the
answer before stated (a fact's date, or the reminder it just set); "move it to
the 16th" after a reminder moves that reminder, never the category "the 16th".
Each gives the sentence the acts already parse (`follow_items.read` swaps it in
for the question) or a line that asks, and None when the turn is neither.

Every date word is read by `ai/recognise.py`: `day_apart` for the span,
`resolve` for a day, `date_mentions` for the dates an answer states.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import date, datetime

from tessellate.core import ring_times
from tessellate.core.calendar_words import MONTHS, day_said
from tessellate.ai import clock_words, phrasing, realise, recognise
from tessellate.ai import recognise_questions

Reading = tuple[str | None, str | None]
Moves = Callable[[str, list[dict], date], bool]

_PLAIN = re.compile(r"\[([^\]]+)\]\([^)]*\)|[*_`]+")
_FROM_NOTE = re.compile(r"\bfrom your (?P<title>.+?) note\b|\[\*\*(?P<bold>[^*\]]+)\*\*\]", re.I)
_REMIND = re.compile(r"^(?:please )?(?:and |also |plus )*(?:remind me|set (?:a|another) reminder|(?:a|another) reminder)\b(?P<rest>.*)$", re.I)
_AND_SPAN = re.compile(r"^(?:and |also |plus )+(?P<rest>.+)$", re.I)
_MOVE = re.compile(
    r"^(?:please )?(?:move|push|shift|change|reschedule|set|make)\s+(?:it|that|this)(?:\s+(?:back|forward))?(?:\s+(?:to|for|on))?\s+(?P<when>.+?)\s*[.!]?$",
    re.I,
)

_DATED_ASKS = (
    "That date is written in the note, and I do not edit a note's words from here. I can remind you on {day} instead. What should it say?",
    "I leave a note's own date as it is. A reminder on {day} works, though: what is it for?",
    "The note keeps its date. Shall I remind you on {day}? Tell me what it is about.",
)
_DATED_UNTITLED = (
    "I can remind you on {day}. What should the reminder say?",
    "{day} it is. What is the reminder for?",
)


def still(*_: object) -> bool:
    return False


def _day(at: datetime, now: datetime) -> str:
    return realise.localised_days(day_said(at, now))


def _clock(at: datetime) -> str:
    return clock_words.clock_time(at)


def _stated_clock(phrase: str, now: datetime) -> bool:
    """Whether `phrase` names a time of day: read from two different clocks, a day
    alone lands on the clock it was read against."""
    one = recognise.resolve(phrase, now.replace(hour=3, minute=17))
    return one is not None and (one.hour, one.minute) != (3, 17)


def _stated_day(history: list[dict], answer: str) -> tuple[int, int, int] | None:
    """(month, day, year or 0) of the one date the last answer is about: its frame's single date (which
    knows the subject even when the rows it lists state others), else the one it states."""
    framed = {str(d) for d in (((history or [{}])[-1].get("frame") or {}).get("dates") or [])}
    if len(framed) == 1:
        year, month, day = (int(part) for part in next(iter(framed)).split("-"))
        return month, day, year
    days = {(m, d, y or 0) for y, m, d, _w in recognise.date_mentions(answer) if m}
    return next(iter(days)) if len(days) == 1 else None


def _anchor(history: list[dict], last, now: datetime) -> tuple[datetime, str, str, bool] | None:  # noqa: ANN001
    """(the day counted from, what it is for, its note's title, whether it is a set reminder),
    from the answer before: a reminder just set, else the one date a fact stated."""
    if last is not None and last.kind == "reminder":
        at = recognise.resolve(last.when, now)
        return (at, last.title, "", True) if at else None
    answer = _PLAIN.sub(lambda m: m.group(1) or "", str((history or [{}])[-1].get("answer") or ""))
    stated = _stated_day(history, answer)
    #: A day with its year is that day (`resolve` rolls a past one a year on: "24 November" said in December is 2027), at the ring time
    #: like the day it would have resolved to (L-chat-327).
    if stated and stated[2]:
        at = datetime.combine(datetime(stated[2], stated[0], stated[1]), ring_times.default_time())
    else:
        at = recognise.resolve(f"{stated[1]} {MONTHS[stated[0] - 1]}", now) if stated else None
    named = _FROM_NOTE.search(answer)
    return (at, "", (named.group("title") or named.group("bold")) if named else "", False) if at else None


_PRONOUNS = frozenset({"it", "this", "that", "them", "these", "those"})


#: "when does my passport expire" is about the passport: the asked verb is no part of its name.
_WHEN_DOES = re.compile(r"^when (?:does|do|did|will|is|are) (?:the |my |our )(?P<x>\S+(?: \S+){0,3}?) [a-z]+$", re.I)


def _framed_subject(history: list[dict]) -> str:
    """What the last answer was about ("passport"), by its frame, when that is a short name."""
    frame = (history or [{}])[-1].get("frame") or {}
    asked = _WHEN_DOES.match(str(frame.get("ask") or "").strip(" ?.!"))
    said = " ".join(str(asked.group("x") if asked and frame.get("subject") else frame.get("subject") or "").split())
    return f"the {said}" if 0 < len(said.split()) <= 4 else ""


def _about(rest: str) -> tuple[str, str]:
    """("Dentist", "the day before") for "about Dentist the day before": the
    subject the person named, then the span; ("", rest) when no span follows."""
    words = " ".join(rest.split())
    span = recognise_questions.span_apart(words)
    if span is None or not words.lower().startswith("about "):
        return "", rest
    at = words.index(span[2])
    subject = words[len("about "):at].strip(" ,")
    return "" if subject.lower() in _PRONOUNS else subject, words[at:]


def _gone(at: datetime, target: datetime, now: datetime) -> str:
    """The day counted back to is past: both days said, and the nearer one there is still time for."""
    if at.date() <= now.date():
        return "That day has already come, so there is nothing to remind you of before it."
    when = "today" if target.date() == now.date() else "a day that has already come"
    nearer = " Say “remind me the day before” instead." if (at.date() - now.date()).days > 1 else ""
    return f"That is {_day(target, now)}, counting back from {_day(at, now)}: {when}.{nearer}"


def _relative(question: str, history: list[dict], last, now: datetime, moves: Moves) -> Reading:  # noqa: ANN001
    """"remind me the day before", "and a week before that"."""
    said = " ".join(question.split())
    found = _REMIND.match(said)
    if found is None and not (last is not None and last.kind == "reminder") and moves(said, history, now.date()):
        return None, None
    found = found or _AND_SPAN.match(said)
    rest = found.group("rest") if found else ""
    subject, rest = _about(rest)
    span = recognise_questions.span_apart(rest) if found else None
    if span is None or len(rest.split()) > 8:
        return None, None
    anchor = _anchor(history, last, now)
    if anchor is None:
        return None, None
    return _apart_from(anchor, recognise_questions.day_apart(rest, anchor[0]), said, subject, history, now)


def _apart_from(anchor: tuple, target: datetime, said: str, subject: str, history: list[dict], now: datetime) -> Reading:
    """The day so far from `anchor`, as the reminder it asks for: a reminder's own words, the note's, or the subject said."""
    at, what, title, is_reminder = anchor
    if is_reminder:
        return f"remind me to {what} on {_day(target, now)} at {_clock(target)}", None
    if target.date() <= now.date():
        return None, _gone(at, target, now)
    if named := subject or (not title and _framed_subject(history)):
        return f"remind me about {named} on {_day(target, now)} at {_clock(datetime.combine(target.date(), ring_times.default_time()))}", None
    if not title:
        return None, phrasing.choose(_DATED_UNTITLED, said, [str(t.get("answer") or "") for t in history], "span").format(day=_day(target, now))
    return f"remind me about the {title} note on {_day(target, now)} at {_clock(datetime.combine(target.date(), ring_times.default_time()))}", None


def _moved(question: str, history: list[dict], last, now: datetime) -> Reading:  # noqa: ANN001
    """"move it to the 16th": the reminder just set, on that day at its own time."""
    found = _MOVE.match(" ".join(question.split()))
    if not found:
        return None, None
    to = recognise.resolve(found.group("when"), now)
    if to is None:
        return None, None
    anchor = _anchor(history, last, now)
    if anchor is None:
        return None, None
    at, what, _title, is_reminder = anchor
    if not is_reminder:
        recent = [str(t.get("answer") or "") for t in history]
        return None, phrasing.choose(_DATED_ASKS, question, recent, "move").format(day=_day(to, now))
    if not _stated_clock(found.group("when"), now):
        to = to.replace(hour=at.hour, minute=at.minute)
    return f"move the reminder {what} to {_day(to, now)} at {_clock(to)}", None


def read(question: str, history: list[dict], now: datetime, last, moves: Moves = still) -> Reading:  # noqa: ANN001
    """(the sentence the question stands for, the line that asks), either or neither. `moves` says whether the
    words move the day the last question named (`composer_shift.moves`): asked, not set."""
    said, ask = _relative(question, history, last, now, moves)
    return (said, ask) if said or ask else _moved(question, history, last, now)
