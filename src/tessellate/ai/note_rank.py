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
from typing import Any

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


def subject(question: str) -> list[str]:
    """The words the request is about, as typed, lower-cased: its subject
    terms without the framing words ("open", "main", "notes")."""
    from tessellate.ai import composer_ask  # the defining module: `composer` re-exports it and reads this module back

    #: composer_lists.clean, inline: importing it closes a cycle through the plan.
    text = " ".join((question or "").split()).lstrip("\\/'\"` ").rstrip("\\/'\"` ")
    terms = composer_ask.subject_terms(text)
    kept = [t.lower() for t in terms if t.lower() not in _FRAME]
    return kept[:_MAX_TERMS]


def stems_of(text: str) -> list[str]:
    """The stems of a request's subject words, as `key` takes them."""
    return _stems(subject(text))


def _stems(words: list[str]) -> list[str]:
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
        for sentence in re.split(r"(?<=[.!?])\s", line)[:2]:
            if said.match(sentence):
                return True
    return False


def key(note: Any, subject_words: list[str], stems: list[str]) -> tuple[int, int]:
    """The note's tier (0 best) and, inside the title tier, its extra words."""
    from tessellate.ai import composer_read

    content = _content(note)
    title = composer_read._title(content)[0]  # noqa: SLF001
    title_stems = _stems([w.lower() for w in re.findall(r"[A-Za-z0-9']+", title)])
    wanted = set(stems)
    if wanted and set(title_stems) - {_stems(["note"])[0]} == wanted:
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


def meaning_of(note: Any, info: dict | None = None) -> float | None:
    """The meaning score the records show for a note (a semantic or hybrid match), or None.
    `info` is the retrieval's `{id: match_info}` (the ids may be text, as the route keeps them) for notes that carry none of their own (an `Entry`)."""
    note_id = note.get("id") if isinstance(note, dict) else getattr(note, "id", None)
    held = info or {}
    own = held.get(note_id) or held.get(str(note_id)) or (note.get("match_info") if isinstance(note, dict) else None) or {}
    score = own.get("score")
    return float(score) if own.get("type") in ("semantic", "hybrid") and isinstance(score, (int, float)) else None


def share() -> float:
    """The search's own share of the best meaning score a match must reach to stand with it."""
    from tessellate.search.search_manager import MEANING_SHARE  # at the call: the search imports this package

    return MEANING_SHARE


def near_best(notes: list, info: dict | None = None) -> set:
    """The ids of the notes a meaning match found at or above the search's floor
    (`search_manager.meaning_floor`: the best score's share, never below the floor)."""
    from tessellate.search.search_manager import MEANING_FLOOR, MEANING_SHARE  # at the call: the search imports this package

    scores = {(n.get("id") if isinstance(n, dict) else n.id): meaning_of(n, info) for n in notes}
    line = max(MEANING_FLOOR, MEANING_SHARE * max((v for v in scores.values() if v is not None), default=0.0))
    return {i for i, v in scores.items() if v is not None and v >= line}


def beaten_by_meaning(scores: list[float | None]) -> list[bool]:
    """Per note: a meaning match stands at or above the search's floor and this note's own score is below
    its share of the best (`search_manager.meaning_floor`), so a title that matches may not lead it."""
    from tessellate.search.search_manager import MEANING_FLOOR, MEANING_SHARE  # at the call: the search imports this package

    best = max((s for s in scores if s is not None), default=0.0)
    if best < MEANING_FLOOR:
        return [False] * len(scores)
    return [(s or 0.0) < MEANING_SHARE * best for s in scores]


def lead_by(items: list, question: str, note_of: Any = lambda x: x, info: dict | None = None) -> list:
    """The items (notes, or composer views that carry one) with the ones most
    plainly about the subject first; the same list when the question names no
    subject. Inside a title tier the newest leads, so Ask and Chat agree
    whatever order they were handed; the rest keeps the order given.

    A title that matches leads only within the search's meaning floor (L-chat-719):
    where a meaning match scores well above the note, the note does not lead it,
    and the notes then go by the score the records show."""
    words = subject(question)
    if not words or len(items) < 2:
        return list(items)
    stems = _stems(words)
    keyed = [(key(note_of(it), words, stems), i, it) for i, it in enumerate(items)]
    scores = [meaning_of(note_of(it), info) for it in items]
    beaten = beaten_by_meaning(scores)
    if any(beaten):
        #: A beaten title match is one of the rest; every note then goes by its shown score, the order given breaking ties.
        keyed = [((3, 0) if beaten[i] else k, i, it) for (k, i, it) in keyed]
        order = {i: -(scores[i] or 0.0) for i in range(len(items))}
    else:
        order = {}
    #: Among notes whose titles hold the subject alike ("Lisbon dinner", "Lisbon trip"), the fuller note is the one
    #: about it: a one-line reminder does not out-lead it by being newer (W7 B1). A "latest" ask keeps recency first.
    fuller = not _RECENCY.search(question or "")
    keyed.sort(key=lambda k: (k[0], order.get(k[1], 0.0), -_size(note_of(k[2])) if fuller and k[0][0] == 2 else 0, -_written(note_of(k[2])) if k[0][0] < 3 else 0.0, k[1]))
    return [it for _, _, it in keyed]


def lead(notes: list, question: str, info: dict | None = None) -> list:
    """The notes with the ones that are most plainly about the subject
    first; the same list when the question names no subject."""
    return lead_by(notes, question, info=info)
