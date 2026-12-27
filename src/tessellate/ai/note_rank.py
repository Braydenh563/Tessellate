"""One ranker for the notes a subject names (audit 1029 C19, C20, C36).

Ask lists them by match count and recency, Chat by retrieval relevance, so the
note that defines a subject ("Sourdough starter") came third in one and last
in the other, and "the garden" put three test notes ahead of the note titled
"Garden". Every shape that lists, opens, summarises or compares notes about a
subject now orders them here, with no model:

1. a note whose title is the subject ("Garden" for "the garden note");
2. a note that defines it in its opening sentences ("Sourdough is a bread ...");
3. a note whose title holds every word of the subject, the shortest title
   first ("Budget 2026" before "Budget check in October");
4. the rest, in the order retrieval gave them.

Within a tier the order given is kept, so the ranker only moves a note
ahead of ones it beats. Works on a note dict or an `Entry` alike. Regexes
here join escaped words with one fixed separator, so they stay linear on long
questions (CodeQL; `tests/test_composer_regex_linear_1029.py`).
"""

from __future__ import annotations

import re

from tessellate.core.lazyre import lazy_compile
from typing import Any

from tessellate.core.sentence_end import SENTENCE_END

#: Words that frame the request and are not what it is about.
_FRAME = frozenset({
    "open", "show", "main", "everything", "all", "latest", "last", "newest", "recent", "note", "notes",
    "page", "pages", "entry", "entries", "summary", "summarise", "summarize", "list", "find", "pull", "up",
    "about", "mine", "me", "my", "the",
})
_MAX_TERMS = 6


def _content(note: Any) -> str:
    if isinstance(note, dict):
        return str(note.get("content") or "")
    return str(getattr(note, "content", "") or "")


def asked_about(question: str) -> list[str]:
    """The words the request is about, as typed, without the asking words."""
    from tessellate.ai import composer_ask  # the defining module: `composer` re-exports it and reads this module back

    return composer_ask.subject_terms(question)


def subject(question: str) -> list[str]:
    """The words the request is about, as typed, lower-cased: its subject
    terms without the framing words ("open", "main", "notes")."""
    #: composer_lists.clean, inline: importing it closes a cycle through the plan.
    text = " ".join((question or "").split()).lstrip("\\/'\"` ").rstrip("\\/'\"` ")
    terms = asked_about(text)
    kept = [t.lower() for t in terms if t.lower() not in _FRAME]
    return kept[:_MAX_TERMS]


def stems_of(text: str) -> list[str]:
    """The stems of a request's subject words, as `key` takes them."""
    return word_keys(subject(text))


def word_keys(words: list[str]) -> list[str]:
    """The key each word is matched on."""
    from tessellate.ai import composer_ask

    return [composer_ask._stem(w) for w in words]  # noqa: SLF001  # the composer's own stemmer (defined in composer_ask), so both read words alike


def _defines(subject_words: list[str], content: str) -> bool:
    """Whether a sentence in the note's first lines says what the subject is
    ("Sourdough is ...", "The sourdough starter means ...")."""
    from tessellate.ai import composer_read

    if not subject_words:
        return False
    said = re.compile(r"^(?:the\s+|a\s+|an\s+)?" + r"\s+".join(re.escape(w) for w in subject_words) + r"\s+(?:is|are|means|refers to)\b", re.I)
    title, start = composer_read._title(content)  # noqa: SLF001
    body = content[start:] if start else content
    lines = [ln.strip(" \t-*#>") for ln in body.splitlines() if ln.strip()]
    for line in lines[:2]:
        for sentence in re.split(SENTENCE_END + r"\s", line)[:2]:
            if said.match(sentence):
                return True
    return False


def key(note: Any, subject_words: list[str], stems: list[str]) -> tuple[int, int]:
    """The note's tier (0 best) and, inside the title tier, its extra words."""
    from tessellate.ai import composer_read

    content = _content(note)
    title = composer_read._title(content)[0]  # noqa: SLF001
    title_stems = word_keys([w.lower() for w in re.findall(r"[A-Za-z0-9']+", title)])
    wanted = set(stems)
    if wanted and set(title_stems) - {word_keys(["note"])[0]} == wanted:
        return 0, 0
    if _defines(subject_words, content):
        return 1, 0
    if wanted and wanted <= set(title_stems):
        return 2, len(title_stems) - len(wanted)
    return 3, 0


def _written(note: Any) -> float:
    """When the note was made, as a sortable number (0 when unknown)."""
    from datetime import datetime

    value = note.get("created_at") if isinstance(note, dict) else getattr(note, "created_at", None)
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value)
        except ValueError:
            return 0.0
    try:
        return value.timestamp() if value is not None else 0.0
    except (AttributeError, OverflowError, OSError, ValueError):
        return 0.0


_RECENCY = re.compile(r"\b(?:latest|last|newest|recent(?:ly)?|new)\b", re.I)


def _size(note: Any) -> int:
    """How many words the note holds, capped so a long dump does not beat a note about the subject."""
    prose = [ln for ln in _content(note).splitlines() if not ln.lstrip().startswith("|")]
    return min(len(" ".join(prose).split()), 60)


def lead_by(items: list, question: str, note_of: Any = lambda x: x) -> list:
    """The items (notes, or composer views that carry one) with the ones most
    plainly about the subject first; the same list when the question names no
    subject. Inside a title tier the newest leads, so Ask and Chat agree
    whatever order they were handed; the rest keeps the order given."""
    words = subject(question)
    if not words or len(items) < 2:
        return list(items)
    stems = word_keys(words)
    keyed = [(key(note_of(it), words, stems), i, it) for i, it in enumerate(items)]
    #: Among notes whose titles hold the subject alike ("Lisbon dinner", "Lisbon trip"), the fuller note is the one
    #: about it: a one-line reminder does not out-lead it by being newer (W7 B1). A "latest" ask keeps recency first.
    fuller = not _RECENCY.search(question or "")
    keyed.sort(key=lambda k: (k[0], -_size(note_of(k[2])) if fuller and k[0][0] == 2 else 0, -_written(note_of(k[2])) if k[0][0] < 3 else 0.0, k[1]))
    return [it for _, _, it in keyed]


def lead(notes: list, question: str) -> list:
    """The notes with the ones that are most plainly about the subject
    first; the same list when the question names no subject."""
    return lead_by(notes, question)


def _says_any(entries: list, notes: list[dict], query: str) -> bool:
    """Whether a note found holds a word of the search, in its text, tags or category (a word and its plural are one)."""
    from tessellate.search.query import search_terms

    terms = [re.sub(r"(?:ies|es|s|y)$", "", t) if len(t) > 3 else t for t in search_terms(query)]
    said = "\n".join([*(f"{e.content} {e.tags}" for e in entries), *(str(n.get("category") or "") for n in notes)]).lower()
    return not terms or any(re.search(rf"\b{re.escape(t)}", said) for t in terms)


def not_matches(entries: list, notes: list[dict], query: str) -> str:
    """What a search result (`notes`, as told) says of itself when it found no note with the words, else ""."""
    #: A related meaning is no mention: "notes on tax" listed the rent and a budget as notes about tax (audit 1222).
    if entries and not _says_any(entries, notes, query):
        return "None of these notes says the words searched for: they are the nearest in meaning. Say so."
    return ""


def found_lead(query: str, total: int, by_meaning: bool) -> str:
    """How a list of notes a search found opens."""
    from tessellate.ai.realise import count_noun

    if query and by_meaning:
        return f"No note says “{query}”. {'These are' if total > 1 else 'This is'} the nearest in meaning."
    return f"I found {count_noun(total, 'note')}" + (f" about “{query}”." if query else ".")


#: The person asks past what they attached.
WIDER = lazy_compile(
    r"\b(?:other|else|elsewhere|anywhere|everywhere|across|related|similar|compared?|versus|vs|connect(?:s|ed|ion|ions)?|"
    r"(?:all|rest) (?:of )?(?:my|the)|my (?:whole |entire )?(?:notes|notebook)|every note)\b",
    re.I,
)
#: "What does it cost", "when is she coming": the thing or person meant is in the note in hand.
IT = lazy_compile(r"\b(?:it|its|this|that|these|those|they|them|he|she|him|her|his|hers|their|here|attached)\b", re.I)


def points(question: str) -> bool:
    """"When is it due": the question is about the thing in hand, not the notebook's calendar or its counts."""
    text = " ".join((question or "").split())
    return bool(IT.search(text)) and not WIDER.search(text)
