"""The search engine's related-word pass (L-general-180): find by meaning
with no model.

With the embedding model off the cosine is zero, so "jogging" never found the
Running log. When the words as typed find next to nothing, each word is ORed
with the words `ai/related_terms` names for it ("jogging" is "running",
"Asia" is "Japan") and the index is asked again; a row found this way ranks
under one the typed words found and says "matched a related word".
"""

from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from tessellate.ai import variants
from tessellate.core import cjk

logger = logging.getLogger(__name__)

#: A row found only by a related word ranks under one holding the words as
#: typed: its bm25 is scaled by this before it is normalised.
RELATED_WEIGHT = 0.5
#: The pass runs only when the words as typed found fewer rows than this: a
#: word on the tip of the tongue finds nothing or next to nothing, and a
#: query that answers itself is not padded with "budget" for "pricing".
RELATED_UNDER = 3
#: What a related row says it matched (the hit's `explain`).
SAID = "matched a related word"


def _quoted(word: str) -> str:
    """A list's word or phrase as an FTS5 string: only letters, digits and spaces survive."""
    return '"' + " ".join("".join(ch if ch.isalnum() else " " for ch in word).split()) + '"'


def _expressions(terms: list, excluded: list) -> list[str]:
    """Every term with its related words, every term first, then any; empty
    when no term has a related word."""
    from tessellate.ai import related_terms

    plain = [term for term in terms if not cjk.has(term) and term.isalnum()]
    groups = related_terms.expand(plain)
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


def related_rows(session: Session, terms: list, asked, kinds: list, space, depth: int, have: list, engine) -> list[dict]:  # noqa: ANN001
    """The rows that hold a word related to each term (then to any), never
    one the typed words already brought, each marked `related`. A quoted
    phrase asks for those exact words, so no other word stands in. `engine`
    is the search engine module, handed in by its caller so this pass never
    imports it back (an import cycle)."""
    if asked.phrases:
        return []
    seen = {(row["kind"], row["ref_id"]) for row in have}
    wanted_is, _has = engine._flag_filters(asked)  # noqa: SLF001
    for expression in _expressions(terms, asked.excluded):
        try:
            found = engine._candidates(session, expression, kinds, space, asked.since, asked.until, depth, flags=wanted_is, tags=asked.filters["tag"])  # noqa: SLF001
        except Exception:  # noqa: BLE001  # a list word FTS5 will not read is no reason to fail a search
            logger.debug("related-word match failed over %d term(s)", len(terms))
            return []
        fresh = [{**row, "score": row["score"] * RELATED_WEIGHT, "related": SAID} for row in found if (row["kind"], row["ref_id"]) not in seen]
        if fresh:
            return fresh
    return []


def typo_and_related(session: Session, rows: list, terms: list, asked, kinds: list, space, depth: int, hybrid: bool, engine) -> tuple:  # noqa: ANN001
    """The rows and terms once a typo is fixed and, when the words found next
    to nothing, the rows their related words find. `engine` is the calling
    search engine module (see `related_rows`)."""
    from tessellate.search import search_manager

    if not rows and terms:
        # **A typo is still a question** (ARCH-07). The vocabulary fix the
        # older path had (`search_manager._corrected_terms`: a word the
        # notes never use, replaced by the closest one they do) was never
        # reached from here, so "gardn" found nothing in the finder.
        fixed = search_manager._corrected_terms(session, terms)  # noqa: SLF001
        if fixed != terms:
            rows = engine._keyword_pass(session, fixed, asked, kinds, space, depth)  # noqa: SLF001
            terms = fixed
    if hybrid and terms and len(rows) < RELATED_UNDER:
        rows = rows + related_rows(session, terms, asked, kinds, space, depth, rows, engine)
    return rows, terms
