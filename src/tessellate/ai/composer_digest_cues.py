"""Small reads of the question and the note for the digest's lead line, kept
out of composer_digest and composer_digest_lines, which sit at their line caps."""

from __future__ import annotations

import re

from tessellate.ai import recognise as recogniser, recognise_questions
from tessellate.core.lazyre import lazy_compile


#: "how much did I deadlift", "how much do I sleep": a measure of something done, not money; the lead is the
#: sentence holding a figure, never the goals' "$5,000" (L-chat-612).
DONE_HOW_MUCH = lazy_compile(r"\bhow much (?:did|do|does|have|can|could) (?:i|you|we) (?!(?:spend|spent|pay|paid|save|saved|earn|earned|owe|cost|charge|lend|lent|borrow|give|gave|make|made|get|got)\b)[a-z]+\b(?!.*\b(?:on|for)\b)", re.I)
MEASURE = re.compile(r"\d")
#: A bare amount the note names as money: "Pay is 29.50 an hour", "rent is 450 a week" (L-chat-1893: "and the pay?"
#: after "where do I work" said no note gives a price).
#: A pay rate ("29.50 an hour"); "45 a month" is left to the asked noun, so "how much data" keeps "60 GB" (ask set).
_RATE = lazy_compile(
    r"\b\d+(?:[.,]\d+)?\s*(?:an?|per|each|/)\s*(?:hour|hr|night|shift|session|lesson)\b"
    r"|\b(?:pay|wage|salary|rent|price|fee|cost)s?\s+(?:is|was|are|were|of)\s+(?:about\s+)?\d", re.I)


class MoneyCue:
    """A sentence that holds an amount of money as the recogniser reads one ("$420", "85 euros") or a rate:
    "how much are the flights" leads with the price, not with the line that merely holds a digit (audit 1030 Z32)."""

    def search(self, text: str) -> bool:
        return recogniser.says_shape("money", text) or bool(_RATE.search(text))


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


def subjectless(view, body: str) -> str:  # noqa: ANN001
    """"Going with Tom." has lost what it is about; the note's title says it ("your Concert note: going with Tom")."""
    if view.titled and view.title and re.match(r"[A-Z][a-z]+ing\b", body) and not body.lower().startswith(("during", "morning", "evening", "nothing", "everything", "something")):
        return f"your {view.title} note: {body[:1].lower()}{body[1:]}"
    return body
