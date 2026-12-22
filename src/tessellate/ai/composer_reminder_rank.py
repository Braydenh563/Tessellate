"""A reminder answers when, and what is to be done; for any other question the notes come first.

Reminders are found with the notes, and their few words matched a question better than the note that
answered it: "do I need a car?" was "Renew car insurance." beside a note that says to hire one
(audit 1222 b1)."""

from __future__ import annotations

import re

from tessellate.ai.composer_ask import _words
from tessellate.core.lazyre import lazy_compile

#: A question about a day, or about what there is to do: a reminder is as good an answer as a note.
_REMINDERS_TOO = lazy_compile(
    r"\b(?:when|due|dates?|day|days|time|until|till|soon|remind\w*|to-?dos?|to do|tasks?|should i|must i|have to|need to|next|today|tonight|tomorrow|"
    r"week|weekend|month|year|upcoming|coming up|planned|plans?|schedule[ds]?|calendar|overdue|booked|appointments?)\b", re.I)
#: A question of fact; "tell me about", "find" and "summarise" want everything there is.
_FACT = lazy_compile(r"^\W*(?:so |and |ok(?:ay)? |hey )*(?:what|which|who|whose|where|why|how|do|does|did|is|are|was|were|can|could|has|have)\b", re.I)


def _held(note: dict, asked: set) -> int:
    return len(asked & set(_words(f"{note.get('title') or ''} {note.get('content') or ''}")))


def notes_first(question: str, notes: list[dict]) -> list[dict]:
    """`notes` without the reminders that say no more of the question than a note does."""
    if not any(n.get("kind") == "reminder" for n in notes or ()) or not _FACT.match(question or "") or _REMINDERS_TOO.search(question):
        return notes
    asked = set(_words(question))
    most = max((_held(n, asked) for n in notes if n.get("kind") != "reminder"), default=0)
    return [n for n in notes if n.get("kind") != "reminder" or _held(n, asked) > most]
