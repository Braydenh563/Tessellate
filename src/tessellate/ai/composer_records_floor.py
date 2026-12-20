"""Matching records stop at the answer's own match floor (L-chat-698, the owner 2026-12-16).

"golf notes" answered "You have two notes about golf." and listed a third note, one about IT
subjects, beside it: found by meaning alone. The digest already leaves a loosely related note out
of its answer when it holds no word of the question (`composer_digest_lines._below_the_floor`);
the records column now cuts at the same line. A note the answer cites stays, whatever it holds
(a meaning-only match that leads the answer is cited), and any other kind of record stays.
"""

from __future__ import annotations

from tessellate.ai import composer, composer_ask, note_rank


def _words(row: dict) -> set[str]:
    tags = " ".join(str(t.get("name") if isinstance(t, dict) else t) for t in row.get("tags") or [])
    text = f"{row.get('title') or ''} {row.get('content') or ''} {row.get('category') or ''} {tags}"
    return set(composer_ask._words(text))  # noqa: SLF001


def below_floor(question: str, rows: list[dict], cited: set[int], info: dict | None = None) -> set[int]:
    """The ids of the note rows to leave out of the column: not cited, holding no word of the subject,
    and not a meaning match standing within the search's own floor of the best (L-chat-719: the
    column keeps what the search found by meaning; this cuts only the weak ones).

    Empty when the question has no subject words, or when no listed note holds one (then the
    column is the meaning search's honest answer and is not trimmed to nothing)."""
    stems = {composer._stem(w) for w in composer_ask.subject_terms(question)}  # noqa: SLF001
    notes = [r for r in rows if r.get("kind") in (None, "", "note")]
    if not stems or not notes:
        return set()
    holding = {r["id"] for r in notes if any(composer._holds(s, _words(r)) for s in stems)}  # noqa: SLF001
    if not holding and not cited:
        return set()
    near = note_rank.near_best(notes, info)
    return {r["id"] for r in notes if r["id"] not in holding and r["id"] not in cited and r["id"] not in near}
