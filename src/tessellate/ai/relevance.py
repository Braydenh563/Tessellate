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

import re

from tessellate.ai import general_ask, meaning, recognise, variants
from tessellate.core import first_line
from tessellate.entry import manager_text
from tessellate.search import search_manager

#: How far over the question's mean score a note only meaning found must stand.
MEANING_LEAD = 0.165
#: For a question about the person, whose honest answer is otherwise "nothing found": the nearest notes may stand
#: this close, and only `NEAREST` of them are kept, when nothing clears `MEANING_LEAD` or holds a word of it.
NEAREST_LEAD = 0.105
NEAREST = 2
#: For a question anyone could answer, a note that holds none of its words stands this far over, or is not sent: "the capital
#: of Portugal" stood 0.22 over with a holiday in Lisbon, and a right note in other words reaches 0.30.
GENERAL_LEAD = 0.25
#: With few notes (`search_manager.FEW_SCORES`) the mean says little: the plain cosine is read as well, for a question about
#: the person (an unrelated note reached 0.68 for a general one).
FEW_NOTES_COSINE = 0.68
#: The searches that rank by likeness. A day, a category or the newest notes is an order, and holds what it holds.
RANKED = frozenset({"semantic", "hybrid", "keyword"})
#: The newest notes, which also stand in when a search matched nothing: they say nothing about the quadratic equation.
NEWEST = "recent"
#: A capital after a small-letter word is a name, not the start of a sentence; one of two ("The Salt Orchard") is not one alone.
_MID_SENTENCE_NAME = re.compile(r"(?<=[a-z] )(?<![A-Z] )[A-Z][a-z]{2,}\b(?! [A-Z])")
#: Words that ask over the whole notebook ("what themes come up"): no note holds them, and every note is meant.
_OVERALL = frozenset(meaning.stem(w) for w in (
    "theme themes pattern patterns trend trends everything anything something overall overview summary recap thinking think thought thoughts feeling feel "
    "mood life forget forgetting forgotten focus priority priorities next interests learned insight insights connect connection connections stuff doing going been"
).split())


def _stems(text: str) -> set[str]:
    """The stems of a note's words, a past form by its verb too: "ran 5km" answers "compare the two runs"."""
    words = meaning.words_of(text)
    return {meaning.stem(w) for w in words} | {meaning.stem(variants.IRREGULAR_PAST[w]) for w in words if w in variants.IRREGULAR_PAST}


def _holds(entry) -> set[str]:  # noqa: ANN001
    return _stems(f"{manager_text.readable_content(entry)} {entry.tags or ''}")


#: Who was paid: "pay Sam", "did Sam charge". "Spent in March" and "at Tesco and on petrol" name nobody paid, and
#: keeping only the notes that say "March" lost every other sum of the month.
_PAYEE = re.compile(r"\b(?:[Pp]ay|[Pp]aid|[Gg]ive|[Gg]ave|[Oo]we)\s+(?P<a>[A-Z][\w'-]+)|\b(?:did|has|does|have)\s+(?P<b>[A-Z][\w'-]+)\s+(?:charged?|billed?|cost|asked?)\b")


def holding_names(question: str, entries: list) -> list:
    """The entries that hold the person the question says was paid ("how much did I pay Sam"), in the same order."""
    said = " ".join(m["a"] or m["b"] for m in _PAYEE.finditer(question))
    named = general_ask.subject_stems(said) - {name.lower() for name in recognise.MONTH_NAMES}
    return [e for e in entries if named & _holds(e)] if named else []


def _said(question: str, held: set[str], personal: bool) -> bool:
    """Whether the note's own words answer to the question's: any of them for a question about the person, most of those
    of one thing it asks about for a general one ("the quadratic equation" is not a note on a chemical equation). A
    question that is no lesson is the note's too when the note holds the thing or the name it points at ("the basil")."""
    if personal:
        return bool(general_ask.subject_stems(question) & held)
    return _close(question, held) or (not general_ask.is_lesson(question) and bool(general_ask.names(question) & held))


def _close(question: str, held: set[str]) -> bool:
    if any(len(asked & held) * 2 > len(asked) for asked in general_ask.subjects(question)):
        return True
    if general_ask.is_lesson(question):
        return False
    things = [*general_ask.the_things(question), *([about] if general_ask.may_be_own(question) and (about := general_ask.the_subject(question)) else [])]
    return any(len(thing & held) * 2 >= len(thing) for thing in things)


def goes_past(question: str, notes: list[dict]) -> bool:
    """Whether an answer may say what no note does: a lesson, or a question anyone could answer that no note sent with
    it is on. "When is rent paid" beside the rent note may not, nor "tell me about the harbor launch" beside the note of
    that name: an invention there would stand under "general knowledge"."""
    if _is_titled(question, notes):
        return False
    if general_ask.is_lesson(question):
        return True
    return is_open(question) and not any(_close(question, words_of(row)) for row in notes)


def _is_titled(question: str, notes: list[dict]) -> bool:
    """Whether "tell me about the X" names a note by its whole title line."""
    things = general_ask.the_things(question) if general_ask.is_told_of(question) else []
    lines = [words_of({"content": row.get("title") or first_line.of(row.get("content"))}) for row in notes]
    return any(thing <= line for thing in things for line in lines)


def words_of(row: dict) -> set[str]:
    """The stems of a sent note's own title and text."""
    return _stems(f"{row.get('title') or ''} {row.get('content') or ''}")


def is_open(question: str) -> bool:
    """Whether anyone could answer it, so a note must bear on it to be sent: a general question, or a bare topic."""
    return general_ask.is_general(question) or general_ask.is_topic(question)


def _on_file(question: str, notes) -> bool:  # noqa: ANN001
    """Whether a note holds the whole of a thing the question asks about in two words or more: the notebook has the
    subject, so a note with one word of it is on it too (the Serverless one, after "cloud computing")."""
    return any(len(asked) > 1 and asked <= held for asked in general_ask.subjects(question) for held in notes)


def _says_as_a_name(question: str, entry) -> bool:  # noqa: ANN001
    """Whether a small-letter word of the question is a name in the note ("how heavy is biscuit": "weighed Biscuit at 6.8 kg").
    A name written small in the note too ("a biscuit") is the thing, not the pet."""
    body = manager_text.readable_content(entry)
    stems = general_ask.subject_stems(question)
    return len(stems) < 3 and any(
        meaning.stem(w.lower()) in stems and not re.search(rf"\b{w.lower()}\b", body)
        for w in _MID_SENTENCE_NAME.findall(body)
    )


def names_it(question: str, row: dict) -> bool:
    """Whether a document, file or board a general question found holds most of its words."""
    return _said(question, words_of(row), False)


def _left_alone(question: str, found, personal: bool) -> bool:  # noqa: ANN001
    """Whether the search's own list stands: an order and not a likeness, or a question over the whole notebook."""
    if found.mode == NEWEST:
        return personal
    return found.mode not in RANKED or (personal and general_ask.subject_stems(question) <= _OVERALL)


def _over(entries: list, score, least: float, most: int | None = None) -> set[int]:  # noqa: ANN001
    """The ids of the entries scoring `least` or more, only the `most` highest of them."""
    return {e.id for e in sorted((e for e in entries if score(e) >= least), key=score, reverse=True)[:most]}


def _nearest(direct: list, lead, cosine, few: bool) -> set[int]:  # noqa: ANN001
    """For a question about the person that no note clearly answers: the close ones, or the nearest two."""
    return (_over(direct, cosine, FEW_NOTES_COSINE) if few else set()) or _over(direct, lead, NEAREST_LEAD, NEAREST)


def _bearing(question: str, direct: list, personal: bool, leads: dict, few: bool) -> set[int]:
    """The ids of the found notes that bear on the question, by meaning or by its words."""
    def lead(entry) -> float:  # noqa: ANN001
        return leads.get(entry.id, (0.0, 0.0))[0]

    def cosine(entry) -> float:  # noqa: ANN001
        return leads.get(entry.id, (0.0, 0.0))[1]

    def least(entry) -> float:  # noqa: ANN001
        return MEANING_LEAD if own or asked & held[entry.id] else GENERAL_LEAD

    own, asked = personal or general_ask.may_be_own(question), general_ask.subject_stems(question)
    held = {e.id: _holds(e) for e in direct}
    by_word = personal or _on_file(question, held.values())
    kept = {e.id for e in direct if lead(e) >= least(e) or _said(question, held[e.id], by_word)}
    kept = _nearest(direct, lead, cosine, few) if personal and not kept else kept
    return kept | {e.id for e in direct if _says_as_a_name(question, e)}


def _rest_of(direct: list, leads: dict | None) -> set[int]:
    """What "what else" and "tell me more" ask for: the notes the answer before left out, as near as a question about the
    person allows (all of them where the words alone found them)."""
    return {e.id for e in direct} if not leads else _over(direct, lambda e: leads.get(e.id, (0.0, 0.0))[0], NEAREST_LEAD)


def keep(session, question: str, found, embeddings, more: bool = False, theirs: bool = False) -> list:  # noqa: ANN001
    """`found.entries` without the notes that do not bear on the question, in the same order. `more`: the turn asks for
    the rest of a subject. `theirs`: it carries on a question about the person, whatever its own words say."""
    entries = list(found.entries)
    personal = theirs or not is_open(question)
    if not entries or _left_alone(question, found, personal):
        return entries
    if found.mode == NEWEST:
        return []
    leads, few = search_manager.meaning_leads(session, question, embeddings)
    if leads is None and not general_ask.is_general(question):
        return entries  # no search by meaning: the words found them
    direct = [e for e in entries if e.id not in found.connected_ids]
    kept = _bearing(question, direct, personal, leads or {}, few)
    if more and kept:
        kept |= _rest_of(direct, leads)
    #: A note the person linked to a match is context for it; with no match left it is context for nothing.
    return [e for e in entries if kept and e.id in kept | found.connected_ids]
