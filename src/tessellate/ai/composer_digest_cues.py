"""Small reads of the question and the note for the digest's lead line, kept
out of composer_digest and composer_digest_lines, which sit at their line caps."""

from __future__ import annotations

import re

from tessellate.ai import recognise_questions
from tessellate.core.lazyre import lazy_compile

#: A body that opens on its day ("24 November", "on Friday") may take its label in front (L-chat-613).
DAY_FIRST = lazy_compile(r"(?:on\s+)?(?:\d|(?:mon|tue|wed|thu|fri|sat|sun|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|next|this|tomorrow|today)[a-z]*\b)", re.I)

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

