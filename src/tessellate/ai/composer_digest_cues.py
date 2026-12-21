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


#: A rate with no currency sign ("Pay is 29.50 an hour") is an amount too (L-chat-1893).
RATE = lazy_compile(r"\b\d[\d,]*(?:\.\d+)?\s*(?:an?|per|/)\s*(?:hour|hr|day|week|fortnight|month|year)\b", re.I)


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
_REASON = lazy_compile(r"\b(?:because|so that|so i|so we|in order|since|reason|due to|as i|as we|why)\b", re.I)


def no_reason(question: str, lines: list[str]) -> list[str]:
    """"why did I book the car service" when no line says a reason: the answer says the notes do not (L-chat-1668)."""
    if not _WHY_ASK.match(" ".join((question or "").split())) or _REASON.search(" ".join(lines)):
        return []
    return ["Your notes do not say why."] if lines else []
