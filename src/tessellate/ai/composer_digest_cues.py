"""Small reads of the question and the note for the digest's lead line, kept
out of composer_digest and composer_digest_lines, which sit at their line caps."""

from __future__ import annotations

import re
from datetime import date

from tessellate.ai import recognise_questions
from tessellate.core.lazyre import lazy_compile


#: "how much did I deadlift", "how much do I sleep": a measure of something done, not money; the lead is the
#: sentence holding a figure, never the goals' "$5,000" (L-chat-612).
DONE_HOW_MUCH = lazy_compile(r"\bhow much (?:did|do|does|have|can|could) (?:i|you|we) (?!(?:spend|spent|pay|paid|save|saved|earn|earned|owe|cost|charge|lend|lent|borrow|give|gave|make|made|get|got)\b)[a-z]+\b(?!.*\b(?:on|for)\b)", re.I)
MEASURE = re.compile(r"\d")
#: "how much data do I get" asks a quantity of a thing that is not money, so a rate ("45 a month", L-chat-1893) is not its answer.
MEASURED_NOUN = lazy_compile(r"\bhow much (?:data|storage|memory|ram|space|bandwidth|disk|water|milk|flour|sugar|salt|rice|fuel|petrol|oil|sleep|time|weight)\b", re.I)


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
#: "when does my lease end" asks for a date, not a habit's weekdays: what ends, expires, starts or falls due has a day of its own.
HABIT_WHEN = lazy_compile(r"\s*(?:when|what time|what days?|which days?)\s+(?:do|does)\s(?!.*\b(?:end|ends|expire|expires|finish|finishes|renew|renews|run out|runs out|lapse|lapses|start|starts|begin|begins|arrive|arrives|depart|departs|launch|launches)\W*$)", re.I)


#: A to-do worded as a bare command ("Call her on Sundays."): said alone it has no subject or verb of its own (audit 1221 C-10), so it is quoted under its note.
IMPERATIVE_LEAD = lazy_compile(r"^(?:call|ring|text|email|ask|tell|buy|book|pay|send|bring|pick|get|take|check|remind|remember|finish|write|read|visit|meet|collect|cancel|order|renew|return|water|clean|fix)\s+\w+", re.I)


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
    from tessellate.ai.composer_digest_sentences import _RELATIVE, _TODAY

    if own or len(piece.split()) > 6 or not _RELATIVE.search(piece):
        return piece
    piece = _week_written(piece, written, _TODAY.get() or written) if written else piece
    return "" if _RELATIVE.search(piece) else piece


def did_ask(when_did, question: str, cue) -> bool:  # noqa: ANN001
    """"When did I ..." wants the sentence that says the doing; a habit asked of ("when do I play golf")
    is answered by its time instead (L-chat-752)."""
    return bool(when_did.match(question)) and not getattr(cue, "habit", False)


#: A rate with no currency sign ("Pay is 29.50 an hour") is an amount too (L-chat-1893).
RATE = lazy_compile(r"\b\d[\d,]*(?:\.\d+)?\s*(?:an?|per|/)\s*(?:hour|hr|day|week|fortnight|month|year)\b", re.I)

#: A price said with no currency sign: "It costs 320", "I paid 45 for it" (L-chat-3402).
BARE_PRICE = lazy_compile(r"\b(?:costs?|priced? (?:is|was|at)|charge[sd]?|pays?|paid)\s+(?:(?:me|us|about|around|only|just)\s+)*\d[\d,]*(?:\.\d+)?\b(?!\s*(?:%|per ?cent|weeks?|days?|months?|years?|times?|people|bills?))", re.I)


def said_before(body: str, words: frozenset, said: set, seen: list[frozenset]) -> bool:
    """The same fact written in two notes, in words that mostly agree (L-chat-1661); records what it was shown."""
    again = body in said or bool(words) and any(w and len(words & w) >= 0.7 * min(len(words), len(w)) for w in seen)
    said.add(body)
    seen.append(words)
    return again


_OWE_ASKED = lazy_compile(r"\b(?:do|did|will|would|should|must) (?:i|we) owe\b|\bwhat (?:i|we) owe\b|\bowe (?:i|we)\b", re.I)
_I_OWE = lazy_compile(r"\b(?:you|i|we) owe\b", re.I)


def owed_mine(asked: str, facts: list) -> list:
    """"what do I owe": the facts that say you owe, when any do; any other ask, or none that do, keeps them all (L-chat-1667)."""
    mine = [f for f in facts if _I_OWE.search(f.body)] if _OWE_ASKED.search(asked or "") else []
    return mine or facts


_WHY_ASK = lazy_compile(r"^(?:and )?why (?:did|do|am|have|was|were|is|are) (?:i|we|my|our)\b", re.I)
_REASON = lazy_compile(r"\b(?:because|so that|so i|so we|in order|since|reason|due to|as i|as we|why|probably|perhaps|maybe|likely|might|must have|may have)\b", re.I)


def no_reason(question: str, lines: list[str]) -> list[str]:
    """"why did I book the car service" when no line says a reason: the answer says the notes do not (L-chat-1668)."""
    if not _WHY_ASK.match(" ".join((question or "").split())) or _REASON.search(" ".join(lines)):
        return []
    return ["Your notes do not say why."] if lines else []


def _week_written(text: str, written: date | None, today: date) -> str:
    """The week a note was written in, said as that week ("this week" in a
    note of 2 September is "in the week of 2 September"): the recogniser
    reads the span, and the one holding the day written is the note's own."""
    from tessellate.ai.composer_digest_sentences import _day, _spans

    if written is None:
        return text
    for found in reversed(_spans(text, written)):
        if found.kind == "range" and found.value[2] == "week" and found.value[0] <= written <= found.value[1]:
            text = f"{text[:found.start]}in the week of {_day(written, today)}{text[found.end:]}"
    return text


def fuller_name(view, name: str) -> bool:  # noqa: ANN001
    """"Maya Fernandez" titles the note about Maya: the name asked, with only more of a name after or before it."""
    return bool(getattr(view, "titled", False)) and bool(re.fullmatch(rf"(?:[A-Z][\w'’-]+ )?(?i:{re.escape(name)})(?: [A-Z][\w'’-]+){{0,2}}", str(view.title or "").strip()))
