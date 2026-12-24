"""A follow-up that needs no new retrieval does not re-send what the last answer already named (L-chat-825).

"why?" or "is that right" after an answer that named a note leans on the answer, which travels in the
history. The retrieval still re-finds the same notes, and each went into the prompt in full again. Only
the notes the last answer named are shortened, and only where the model can undo it: the cut says
`get_note(id)` reads the rest (`librarian.note_for_prompt`). A question that asks for more, names
something new, or has no turn before it is built exactly as before.
"""

from __future__ import annotations

import re

#: What a note the last answer named is cut to: enough to recognise it, the answer holds the rest.
NAMED_NOTE_CHARS = 240
_LONGEST_FOLLOW_UP_WORDS = 10
_BACK_REFERENCE = re.compile(r"\b(that|this|it|those|them|these|above|earlier|before|why|how come)\b", re.I)
_WORD = re.compile(r"[a-z0-9']+")
#: Words that carry no subject of their own; any other word the turn before lacks makes the question a new one.
_FUNCTION_WORDS = frozenset(
    "a an the is was are were be do does did how why what when where who which come that this it those them these "
    "above earlier before so then and or but not me you i my your please say again mean right correct sure really".split()
)


def reuses_last_answer(question: str, history: list[dict] | None) -> bool:
    """True for a short question that points back at the answer before it and brings no word of its own.

    Conservative on purpose: a word that is in neither the turn before nor the stop list means the
    question is about something else, and that question gets its notes whole."""
    turns = [t for t in (history or []) if str(t.get("question", "")).strip() and str(t.get("answer", "")).strip()]
    words = _WORD.findall((question or "").lower())
    if not turns or not words or len(words) > _LONGEST_FOLLOW_UP_WORDS:
        return False
    if not _BACK_REFERENCE.search(question or ""):
        return False
    seen = set(_WORD.findall(f"{turns[-1]['question']} {turns[-1]['answer']}".lower()))
    return all(word in seen or word in _FUNCTION_WORDS for word in words)


def _norm(text: str) -> str:
    return " ".join(str(text or "").lower().split())


def named_by_last_answer(history: list[dict] | None, note: dict) -> bool:
    """Whether the turn before named this note (its `objects` are titles, `chatTurnObjects` in answer-kit.js)."""
    objects = ((history or [{}])[-1].get("objects") or []) if history else []
    head = _norm(f"{note.get('title') or ''} {str(note.get('content') or '')[:200]}")
    return any(_norm(o) and _norm(o) in head for o in objects)


def named_ids(question: str, notes: list[dict], history: list[dict] | None) -> set:
    """The ids of the notes to send short this turn; empty when the turn is not a no-retrieval follow-up."""
    if not reuses_last_answer(question, history):
        return set()
    return {n.get("id") for n in notes if n.get("id") is not None and named_by_last_answer(history, n)}
