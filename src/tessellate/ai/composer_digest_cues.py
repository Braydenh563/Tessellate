"""Small reads of the question and the note for the digest's lead line, kept
out of composer_digest and composer_digest_lines, which sit at their line caps."""

from __future__ import annotations

import re
from contextvars import ContextVar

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


#: "Rent 210 a week" is an amount of money though it holds no sign (L-chat-940: "how much is rent" led with groceries).
RATE = lazy_compile(r"\b\d[\d,.]*\s*(?:a|per|/|each)\s*(?:day|week|fortnight|month|quarter|year)\b", re.I)
#: "what should I get mum", "what does she want": the lead is the line that says the wish, not the birthday's date (L-chat-940).
WISH_ASK = lazy_compile(r"\b(?:what|which)\b.*\b(?:should|shall|can|could|do|does|would)\b.*\b(?:get|buy|give|gift)\b|\bwhat (?:does|do|did|would)\b.*\b(?:want|wish|like|love)\b|\bgift ideas?\b", re.I)


class _Wish:
    def search(self, text: str) -> bool:
        return bool(re.search(r"\b(?:want|wants|wanted|wish|wishes|wished|likes?|loves?|would like|hoping|asked for|gift|present)\b", text or "", re.I))


WISH = _Wish()


#: Whether this answer is of one asked slot ("when", "how much", "where"): only then does "Also" hold the lines that share the
#: subject and no more; "tell me about the dentist" says the whole note (L-chat-940).
SLOT: ContextVar[bool] = ContextVar("digest_slot_ask", default=False)


def fresh(stems):  # noqa: ANN001, ANN201
    """`stems`, handed on after the last answer's slot ask is forgotten."""
    SLOT.set(False)
    return stems


def slot(cue):  # noqa: ANN001, ANN201
    """`cue`, handed on, noting whether the question asks for one slot."""
    SLOT.set(cue is not None)
    return cue


def shares_subject(fact, stems) -> bool:  # noqa: ANN001
    """Whether a line speaks of the subject: in its own words, or as a line of the note titled or filed for it ("She likes gardening")."""
    from tessellate.ai import composer

    return any(composer._holds(st, set(composer._words(fact.body)) | fact.view.filed_words | fact.view.title_words) for st in stems)  # noqa: SLF001
