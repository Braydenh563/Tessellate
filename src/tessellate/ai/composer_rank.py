"""One ranking rule for every answer shape (L-chat-318): the note titled as
asked, then a note whose title holds the words asked, then a note tagged with
them, then a note that only mentions them; a note that is only a title comes
last, so it never leads. Caps cut from the tail of this order, never by date.

Only a heading the person wrote counts as a title: a title-less note's first
line ("gym today. bench 60 kg") is its words, not its name."""

from __future__ import annotations

import re

from tessellate.ai import composer_frame

_WORD = re.compile(r"[^\W_]+", re.UNICODE)


def _words(text: str) -> set[str]:
    return {w[:-1] if len(w) > 3 and w.endswith("s") else w for w in _WORD.findall(text.lower())}


def tier(note: dict, subject: str) -> int:
    """0 title is the subject, 1 title holds it, 2 tagged with it, 3 body only, 4 only a title."""
    content = str(note.get("content") or "").strip()
    if composer_frame.own_title(content):
        return 4
    asked = _words(subject)
    title = composer_frame._title_of(content)  # noqa: SLF001 (the heading the person wrote, never a first line)
    if asked and title and _words(title) == asked:
        return 0
    if asked and title and asked <= _words(title):
        return 1
    if asked and asked <= _words(" ".join(str(t) for t in note.get("tags") or ())):
        return 2
    return 3


#: What a note that sets a subject out calls itself: the others record it.
_DEFINES = re.compile(r"\b(?:plan|project|goals?|overview|brief|guide|roadmap|programme|introduction|syllabus|strategy)\b", re.I)


def _order(note: dict, subject: str) -> tuple[int, int]:
    """The tier, but a plan or an overview of the subject, named or tagged with it, leads what is only named with it:
    "Marathon plan" (#running) comes before "Running shoes" (L-chat-2232)."""
    at = tier(note, subject)
    title = composer_frame._title_of(str(note.get("content") or "").strip())  # noqa: SLF001
    return (1, 0) if at in (1, 2) and title and _DEFINES.search(title) else (at, 1)


def ranked(notes: list[dict], subject: str) -> list[dict]:
    """`notes` in the one order, stable within a tier (the caller's order breaks ties)."""
    return sorted(notes, key=lambda n: _order(n, subject))


def worded(sentences: list, views: dict) -> list:
    """`sentences` without those of a note that is only a title: it has no words to quote or to tell in a
    chronology ("Before that, on 4 December: Moss monster names"; L-chat-318, 333)."""
    return [s for s in sentences if not composer_frame.own_title(str(views[s.note_id].note.get("content") or ""))]


def by_tier(sentences: list, views: dict, terms: list[str]) -> list:
    """`sentences` (each of a note in `views`) in the one order of their notes, stable within a tier."""
    return sorted(sentences, key=lambda s: tier(views[s.note_id].note, " ".join(terms)))
