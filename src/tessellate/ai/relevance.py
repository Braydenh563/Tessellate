"""Which found notes a model is sent, and shown as the answer's sources (INBOX 1997, L-chat-3655).

The search always comes back with something: its floor is half a deviation over the query's own mean, so "teach
me the quadratic equation" brought six notes. That is right for a list a person looks through and wrong for a
prompt, where every note is read as evidence.

**Measured** (2026-12-26, bge-small-en-v1.5, 24 notes, 62 questions): how far a note's cosine stands over the mean
for that question separates the two where the cosine itself does not (an unrelated note scored 0.68, a right one
0.61). Right notes sharing no word with the question stood 0.17 to 0.30 over it, save three at 0.11 to 0.13; the
best unrelated note stood 0.05 to 0.12, once 0.16.
"""

from __future__ import annotations

from tessellate.ai import general_ask, meaning
from tessellate.entry import manager_text
from tessellate.search import search_manager

#: How far over the question's mean score a note only meaning found must stand.
MEANING_LEAD = 0.165
#: For a question about the person, whose honest answer is otherwise "nothing found": the nearest notes may stand
#: this close, and only `NEAREST` of them are kept, when nothing clears `MEANING_LEAD` or holds a word of it.
NEAREST_LEAD = 0.105
NEAREST = 2
#: With few notes (`search_manager.FEW_SCORES`) the mean says little: the plain cosine is read as well, for a question about
#: the person (an unrelated note reached 0.68 for a general one).
FEW_NOTES_COSINE = 0.68
#: The searches that rank by likeness. A day, a category or the newest notes is an order, and holds what it holds.
RANKED = frozenset({"semantic", "hybrid", "keyword"})
#: Words that ask over the whole notebook ("what themes come up"): no note holds them, and every note is meant.
_OVERALL = frozenset(meaning.stem(w) for w in (
    "theme themes pattern patterns trend trends everything anything something overall overview summary recap thinking think thought thoughts feeling feel "
    "mood life forget forgetting forgotten focus priority priorities next interests learned insight insights connect connection connections stuff doing going been"
).split())


def _holds(entry) -> set[str]:  # noqa: ANN001
    return {meaning.stem(w) for w in meaning.words_of(f"{manager_text.readable_content(entry)} {entry.tags or ''}")}


def _said(question: str, held: set[str], personal: bool) -> bool:
    """Whether the note's own words answer to the question's: any of them for a question about the person, most of
    those of one thing it asks about for a general one ("the quadratic equation" is not a note on a chemical equation)."""
    if personal:
        return bool(general_ask.subject_stems(question) & held)
    return any(len(asked & held) * 2 > len(asked) for asked in general_ask.subjects(question))


def names_it(question: str, row: dict) -> bool:
    """Whether a document, file or board a general question found holds most of its words."""
    held = {meaning.stem(w) for w in meaning.words_of(f"{row.get('title') or ''} {row.get('content') or ''}")}
    return _said(question, held, False)


def keep(session, question: str, found, embeddings) -> list:  # noqa: ANN001
    """`found.entries` without the notes that do not bear on the question, in the same order."""
    entries = list(found.entries)
    asked = general_ask.subject_stems(question)
    if not entries or found.mode not in RANKED:
        return entries
    personal = not general_ask.is_general(question)
    if personal and asked <= _OVERALL:
        return entries
    leads, few = search_manager.meaning_leads(session, question, embeddings)
    if personal and leads is None:
        return entries  # no search by meaning: the words found them
    leads = leads or {}

    def lead(entry) -> float:  # noqa: ANN001
        return leads.get(entry.id, (0.0, 0.0))[0]

    direct = [e for e in entries if e.id not in found.connected_ids]
    kept = {e.id for e in direct if lead(e) >= MEANING_LEAD or _said(question, _holds(e), personal)}
    if personal and few and not kept:
        kept = {e.id for e in direct if leads.get(e.id, (0.0, 0.0))[1] >= FEW_NOTES_COSINE}
    if personal and not kept:
        nearest = sorted((e for e in direct if lead(e) >= NEAREST_LEAD), key=lead, reverse=True)
        kept = {e.id for e in nearest[:NEAREST]}
    #: A note the person linked to a match is context for it; with no match left it is context for nothing.
    return [e for e in entries if e.id in kept or (kept and e.id in found.connected_ids)]
