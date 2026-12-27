"""A note's "now" is its own day's now (INBOX 1767 b, d). "Now I am spending the
weekend relaxing", written on 1 November and told on 11 November, is not today's
news: the line says the day it was written ("On 1 November, you mentioned that you
were spending the weekend relaxing"), the time word that no longer holds is
dropped, and the app's own retelling is made natural ("for gym" at the end of
"done legs" is "at the gym", a dropped apostrophe is put back). The person's
own quoted words are never touched."""

from __future__ import annotations

from tessellate.ai import realise

import re
from datetime import date

from tessellate.ai.recognise_questions import AT_THE_TIME_WORD as _AT_THE_TIME
from tessellate.ai.recognise_questions import DROPPED_NOW_WORD as _DROPPED
from tessellate.ai.recognise_questions import STALE_TIME_WORD as _STALE
from tessellate.ai.recognise_questions import THAT_TIME_WORD as _THAT_WORDS
from tessellate.core.calendar_words import MONTH_ALT
from tessellate.core.lazyre import lazy_compile

_THAT = {"tonight": "that night", "this morning": "that morning", "this afternoon": "that afternoon",
         "this evening": "that evening", "this weekend": "that weekend", "this week": "that week", "this month": "that month"}
_NT = lazy_compile(r"\b(have|has|had|do|does|did|was|were|is|are|would|could|should|ca|wo)nt\b|\b(cant|wont)\b", re.I)
_QUOTED = lazy_compile(r"“[^”]*”")
_FOR_GYM = lazy_compile(r"(\b(?:done|did|do|doing|trained)\b[^“”]*?) for (?:the )?gym(?=\.?$)", re.I)


def _day_said(written: date, today: date) -> str:
    return realise.say_day(written, today, weekday=False)


def _unstale(body: str) -> str:
    body = _THAT_WORDS.sub(lambda m: _THAT[m.group(0).lower()], body)
    body = _AT_THE_TIME.sub("at the time", body)
    return _DROPPED.sub("", body).strip()


def _apostrophes(text: str) -> str:
    """"you havent been" is "you haven't been" in the app's own retelling."""
    def fix(m: re.Match) -> str:
        word = m.group(0)
        return word[:-2] + "n't" if word.lower() not in ("cant", "wont") else {"cant": "can't", "wont": "won't"}[word.lower()]

    return "".join(part if part.startswith("“") else _NT.sub(fix, part) for part in re.split(r"(“[^”]*”)", text))


def natural(text: str) -> str:
    """The retelling `text`, outside any quote, as a person would say it."""
    return _apostrophes(_FOR_GYM.sub(r"\1 at the gym", text)) if not _QUOTED.fullmatch(text.strip()) else text


#: How many days a note's moment holds (the owner, 2026-12-13: "I was doing that back in november ... but
#: Im not now doing it"; "anything older than a few days is said in the past with the exact day").
FEW_DAYS = 3
#: Nor is "you now fly out Saturday 9 January": the "now" of a sentence that gives its own date is what stands since.
_CORRECTED = lazy_compile(rf"\bnow(?=\s+(?:on\s+|at\s+)?\d|[^.!?\n]{{1,80}}\b(?:\d{{1,2}}(?:st|nd|rd|th)? (?:{MONTH_ALT})|(?:{MONTH_ALT}) \d{{1,2}})\b)", re.I)
#: The tense of a moment, said in the second person: "you are spending", "you're thinking of", "you've been",
#: "you haven't been". A standing taste or holding ("you like golf", "you have a set of irons") is not one.
_OF_THE_MOMENT = lazy_compile(r"\byou(?:'re| are) (?!going to\b)[a-z]+ing\b|\byou(?:'ve| have| haven'?t| have not) been\b", re.I)
#: "how busy with assignments you had been relaxing" (the owner's note, said back): the "how" clause keeps
#: its words together ("how busy you had been with assignments") and a last word that only repeats one the
#: sentence already said is the writer's slip, not a new clause.
_HOW_WITH = lazy_compile(r"\bhow (\w+) (with [\w' ]{2,40}?) (you (?:had|have|'d|'ve) been)\b(?: ([a-z]+ing)\b)?", re.I)


def stale(body: str, written: date | None, today: date | None) -> bool:
    """Whether `body` (second person) says a moment that was the note's, not today's: a time word in a note
    from before today, or a moment's tense in one older than `FEW_DAYS`."""
    if not written or not today:
        return False
    gap = (today - written).days
    #: "Your export deadline is now 9 November" corrects a date; it is not a moment of the note's.
    body = _CORRECTED.sub("", body)
    return bool(gap >= 1 and _STALE.search(body) or gap > FEW_DAYS and _OF_THE_MOMENT.search(body))


def mend_how(body: str) -> str:
    def said(m: re.Match) -> str:
        echo = m.group(4)
        tail = "" if not echo or re.search(rf"\b{re.escape(echo)}\b", body[:m.start()], re.I) else f", {echo}"
        return f"how {m.group(1)} {m.group(3)} {m.group(2)}{tail}"

    return _HOW_WITH.sub(said, body)


def as_then(body: str, written: date | None, today: date | None, shift) -> str:  # noqa: ANN001
    """`body` as of the day it was written when it says that day's moment (`stale`): its time words go or
    become "that weekend", its tense goes one back (`shift`), and its clauses stay whole; else unchanged."""
    return mend_how(shift(_unstale(body))) if stale(body, written, today) else body


def dated(lead: str, body: str, written: date | None, today: date | None, say, shift) -> tuple[str, str]:  # noqa: ANN001
    """(lead, line) for a note's `body` told on `today`: when it says the
    moment it was written in (`stale`), its own day leads, the word goes and
    the clause is one tense back (`shift`)."""
    if stale(body, written, today):
        body = as_then(body, written, today, shift)
        lead = lead or f"on {_day_said(written, today)}, "
    return lead, natural(say(body))
