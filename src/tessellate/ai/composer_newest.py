"""'Which is newest?' over the items the last answers listed (L-chat-738, L-chat-1894).

A follow-on that ranks what was just shown by date ("which is newest", "the
oldest one?") is answered from those sentences, never a new search: the job
applications row was told "Your notes don't hold that, since it's general
knowledge". Newest is the latest date not after today, so a closing date ahead
is not read as the newest application."""

from __future__ import annotations

import re
from datetime import date, datetime

from tessellate.ai import recognise
from tessellate.core import clock

_ASK = re.compile(
    r"^(?:and |so |ok |okay )?(?:which|what)(?: one)?(?:'s| is| was| one is| one was| of them is| of these is)? (?:the )?"
    r"(?P<end>newest|latest|most recent|oldest|earliest)(?: one)?[?.! ]*$",
    re.I,
)
#: A sentence told in the past ("You applied to PwC on 3 December"): its yearless day is the last one, not the next.
_PAST = re.compile(r"\b(?:was|were|had|did|went|got|[a-z]{3,}ed)\b", re.I)
_YEAR = re.compile(r"\b(?:19|20)\d\d\b")
_MARKS = re.compile(r"\*\*[^*]*\*\*|\[([^\]]*)\]\([^)]*\)")


def sentences(answer: str) -> list[str]:
    """An answer's sentences with its bold labels and links taken out; "4.50" is not cut at its point."""
    plain = _MARKS.sub(lambda m: m.group(1) or "", answer or "")
    return [s.strip(" -*") for s in re.split(r"(?<=[.!?])\s+|\n+", plain) if s.strip(" -*")]


def _dated(answer: str, today: date) -> list[tuple[date, str]]:
    """Each sentence of an answer with the one date it names."""
    out = []
    for sentence in sentences(answer):
        days = [s.value for s in recognise.recognise(sentence, now=datetime.combine(today, datetime.min.time()))
                if s.kind == "date" and s.rank == 0 and isinstance(s.value, date)]
        if len(days) != 1 or len(sentence.split()) <= 2:
            continue
        day = days[0]
        if day > today and _PAST.search(sentence) and not _YEAR.search(sentence):
            day = day.replace(year=day.year - 1, day=min(day.day, 28 if day.month == 2 else day.day))
        out.append((day, sentence.rstrip(".")))
    return out


def reply(question: str, history: list[dict] | None) -> str | None:
    """The newest (or oldest) dated item of the nearest answer that listed two or more."""
    found = _ASK.match(" ".join(str(question or "").split()))
    if not found or not history:
        return None
    today = clock.today()
    for turn in reversed(history[-4:]):
        dated = [(d, s) for d, s in _dated(str(turn.get("answer") or ""), today) if d <= today]
        if len(dated) >= 2:
            newest = found.group("end").lower() in ("newest", "latest", "most recent")
            when, said = (max if newest else min)(dated, key=lambda pair: pair[0])
            return f"The {'newest' if newest else 'oldest'} is this one: {said[:1].lower() + said[1:]}."
    return None
