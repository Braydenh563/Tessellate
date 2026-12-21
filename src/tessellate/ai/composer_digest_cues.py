"""Small reads of the question and the note for the digest's lead line, kept
out of composer_digest and composer_digest_lines, which sit at their line caps."""

from __future__ import annotations

import re

from tessellate.ai import recognise_questions
from tessellate.core.lazyre import lazy_compile


#: "how much did I deadlift", "how much do I sleep": a measure of something done, not money; the lead is the
#: sentence holding a figure, never the goals' "$5,000" (L-chat-612).
DONE_HOW_MUCH = lazy_compile(r"\bhow much (?:did|do|does|have|can|could) (?:i|you|we) (?!(?:spend|spent|pay|paid|save|saved|earn|earned|owe|cost|charge|lend|lent|borrow|give|gave|make|made|get|got)\b)[a-z]+\b(?!.*\b(?:on|for)\b)", re.I)
MEASURE = re.compile(r"\d")


def ahead_of(view) -> bool:  # noqa: ANN001
    """"Japan trip: ... Flights booked for 10 March" is a trip ahead, never "At the Japan trip on 15 September" (L-chat-613)."""
    return view is not None and recognise_questions.set_for_later(str(view.note.get("content") or ""))


def asked_names(question: str) -> set[str]:
    """A capital the asker wrote before a noun inside the question ("the Japan trip") is a name too (L-chat-613);
    a bare subject ("about Mum") is left to the notes' own reading."""
    return {w.lower() for w in re.findall(r"(?<=[\w,] )([A-Z][\w'-]*)(?= [a-z])", question or "") if w != "I"}


def agreed_names(question: str, written: set[str]) -> set[str]:
    """A bare subject the asker capitalised that the notes write with a capital too ("for Japan?",
    "Japan trip: ...") is a name both ways: "your Japan trip note", not "japan trip" (L-chat-637)."""
    return {w.lower() for w in re.findall(r"(?<=[\w,] )([A-Z][\w'-]*)", question or "") if w != "I" and w in written}



def names(question: str, inside: set[str], written: set[str]) -> set[str]:
    """The answer's names: those written inside the notes, those asked, and those agreed both ways."""
    from tessellate.ai.composer_digest_sentences import CAPITAL_ONLY

    named = inside | asked_names(question)
    agreed = agreed_names(question, written)
    CAPITAL_ONLY.set(agreed - named)
    return named | agreed


#: A "when" asked of a habit, in the present: "when do I play golf", "what time does Sam train".
HABIT_WHEN = lazy_compile(r"\s*(?:when|what time|what days?|which days?)\s+(?:do|does)\s", re.I)


class WhenCue:
    """What a "when" answer leads with: a habit's weekdays, or a sentence that
    holds a day as the recogniser reads one ("Exam on 12 November", where the
    old month pattern wanted "in November")."""

    _DAYS = re.compile(r"\b(mon|tues|wednes|thurs|fri|satur|sun)days\b", re.I)

    def __init__(self, habit: bool = False) -> None:
        self.habit = habit

    def search(self, text: str) -> bool:
        return self.score(text) > 0

    def score(self, text: str) -> int:
        """2 for a day named, 1 for a habit's weekdays or a window ("this
        week"): "Beta on 10 November" answers a "when" before "this week I
        prepared the beta" does (audit 1030 Z21). Asked as a habit ("when do I
        play golf"), the habit's time leads: 3 (L-chat-752: it led with "started
        playing golf in March")."""
        from tessellate.ai.composer_digest_sentences import _spans

        kinds = {s.kind for s in _spans(text, None)}
        weekly = bool(self._DAYS.search(text)) or "recurrence" in kinds
        if self.habit and weekly:
            return 3
        return 2 if kinds & {"date", "datetime"} else int(weekly or "range" in kinds)


def relative_said(piece: str, own: bool, written) -> str:  # noqa: ANN001
    """A short piece that says "this week" is said as the week it was written ("in the week of 10 November");
    one still relative ("Uni starts back next week.") is "", left out (L-chat-752)."""
    from tessellate.ai.composer_digest_lines import _week_written
    from tessellate.ai.composer_digest_sentences import _RELATIVE, _TODAY

    if own or len(piece.split()) > 6 or not _RELATIVE.search(piece):
        return piece
    piece = _week_written(piece, written, _TODAY.get() or written) if written else piece
    return "" if _RELATIVE.search(piece) else piece


def did_ask(when_did, question: str, cue) -> bool:  # noqa: ANN001
    """"When did I ..." wants the sentence that says the doing; a habit asked of ("when do I play golf")
    is answered by its time instead (L-chat-752)."""
    return bool(when_did.match(question)) and not getattr(cue, "habit", False)
