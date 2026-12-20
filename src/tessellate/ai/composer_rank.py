"""One ranking rule for every answer shape (L-chat-318): the note titled as
asked, then a note whose title holds the words asked, then a note tagged with
them, then a note that only mentions them; a note that is only a title comes
last, so it never leads. Caps cut from the tail of this order, never by date.

Only a heading the person wrote counts as a title: a title-less note's first
line ("gym today. bench 60 kg") is its words, not its name."""

from __future__ import annotations

import re

from tessellate.ai import composer_frame, note_rank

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


def ranked(notes: list[dict], subject: str) -> list[dict]:
    """`notes` in the one order, stable within a tier (the caller's order breaks ties)."""
    return sorted(notes, key=lambda n: tier(n, subject))


def worded(sentences: list, views: dict) -> list:
    """`sentences` without those of a note that is only a title: it has no words to quote or to tell in a
    chronology ("Before that, on 4 December: Moss monster names"; L-chat-318, 333)."""
    return [s for s in sentences if not composer_frame.own_title(str(views[s.note_id].note.get("content") or ""))]


def tiers(sentences: list, views: dict, terms: list[str]) -> dict[int, int]:
    """`{note id: tier}` for the notes of `sentences`. A title that matches leads only within the search's
    meaning floor (L-chat-719): one a meaning match scores well above is of the body tier, as in `note_rank.lead`."""
    ids = list(dict.fromkeys(s.note_id for s in sentences))
    found = {i: tier(views[i].note, " ".join(terms)) for i in ids}
    beaten = note_rank.beaten_by_meaning([note_rank.meaning_of(views[i].note) for i in ids])
    return {i: 3 if b and found[i] < 3 else found[i] for i, b in zip(ids, beaten, strict=True)}


def by_tier(sentences: list, views: dict, terms: list[str]) -> list:
    """`sentences` (each of a note in `views`) in the one order of their notes, stable within a tier."""
    held = tiers(sentences, views, terms)
    return sorted(sentences, key=lambda s: held[s.note_id])
