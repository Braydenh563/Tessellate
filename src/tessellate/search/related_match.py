"""The FTS5 expressions of the related-word search (L-general-180, 190), apart from the engine.

`related_pass` (the search engine's pass) and `search_manager.keyword_search`
(Chat's note find) both build their expression here, so neither imports the
other.
"""

from __future__ import annotations

from tessellate.ai import variants
from tessellate.core import cjk


def _quoted(word: str) -> str:
    """A list's word or phrase as an FTS5 string: only letters, digits and spaces survive."""
    return '"' + " ".join("".join(ch if ch.isalnum() else " " for ch in word).split()) + '"'


def expressions(terms: list, excluded: list, *, whole: bool = False) -> list[str]:
    """Every term with its related words, every term first, then any; empty
    when no term has a related word. `whole` reads a topic's name of several
    words as one phrase (`related_terms.phrased`)."""
    from tessellate.ai import related_terms

    plain = [term for term in terms if not cjk.has(term) and term.isalnum()]
    groups = related_terms.expand(plain, whole=whole)
    if not any(len(group) > 1 for group in groups):
        return []
    parts = ["(" + " OR ".join([variants.fts_group(group[0]), *(q for q in map(_quoted, group[1:]) if q != '""')]) + ")" for group in groups]
    out = []
    for joiner in (" AND ", " OR "):
        expression = joiner.join(parts)
        for word in excluded:
            safe = "".join(ch for ch in word if ch.isalnum() or ch in "_-")
            if safe:
                expression = f"({expression}) NOT {safe}"
        out.append(expression)
    return out


def scores(terms: list, matching, on: bool = True, loose: bool = False) -> dict:  # noqa: ANN001
    """`matching(expr=...)`'s scores for the related expression (every term
    with its related words; `loose`, any term with its related words), or {}
    when `on` is off. Runs only once no typed word matched at all: "shrine at
    dawn" is the note that says "sunrise" (L-chat-464). A topic's name is read
    whole: "sailing" is no note that says "water" (Chat's find, under the words as typed).
    The loose one needs a related word for every term: a word nothing relates to
    is the asker's own, and "my yoga class" is no Running note through "yoga"'s sport."""
    if not on:
        return {}
    if loose:
        from tessellate.ai import related_terms

        plain = [term for term in terms if not cjk.has(term) and term.isalnum()]
        if not all(len(group) > 1 for group in related_terms.expand(plain, whole=True)):
            return {}
    return next((found for expression in expressions(terms, [], whole=True)[1 if loose else 0:][:1] if (found := matching(require_all=True, expr=expression))), {})
