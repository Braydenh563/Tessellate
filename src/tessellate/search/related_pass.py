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
from dataclasses import replace

from sqlalchemy.orm import Session

from tessellate.search import related_match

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


def naming(word: str) -> str:
    """`SAID` with the word named, once the row is written up (`matched.near`)."""
    return f"matched the related word \u201c{word.lower()}\u201d"


def related_rows(session: Session, terms: list, asked, kinds: list, space, depth: int, have: list, engine) -> list[dict]:  # noqa: ANN001
    """The rows that hold a word related to each term (then to any), never
    one the typed words already brought, each marked `related`. A quoted
    phrase asks for those exact words, so no other word stands in. `engine`
    is the search engine module, handed in by its caller so this pass never
    imports it back (an import cycle)."""
    if asked.phrases:
        return []
    seen = {(row["kind"], row["ref_id"]) for row in have}
    #: Beside a real answer they only top the list up to `RELATED_UNDER`, and each must be near every word: one hit for
    #: "invoices overdue" was followed by ten notes that said client, supplier or late.
    expressions = related_match.expressions(terms, asked.excluded)[: 1 if have else None]
    room = RELATED_UNDER - len(have) if have else None
    wanted_is, _has = engine._flag_filters(asked)  # noqa: SLF001
    scored = replace(asked, texts=True)  # the nearest of them lead, whoever asks
    for expression in expressions:
        try:
            found = engine._candidates(session, expression, kinds, space, asked.since, asked.until, depth, flags=wanted_is, tags=asked.filters["tag"], asked=scored)  # noqa: SLF001
        except Exception:  # noqa: BLE001  # a list word FTS5 will not read is no reason to fail a search
            logger.debug("related-word match failed over %d term(s)", len(terms))
            return []
        fresh = [{**row, "score": row["score"] * RELATED_WEIGHT, "related": SAID} for row in found if (row["kind"], row["ref_id"]) not in seen]
        if fresh:
            return fresh[:room]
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


def under_typed(made: list) -> list:
    """`(Scored, tier)` pairs with every related row's score below the lowest of
    the rows the typed words found. The weight above is on bm25 alone, which a
    short note full of the related word still wins against one long note holding
    the typed one, and a list sorted by score then led with the guess."""
    typed = [scored.score for scored, _level in made if scored is not None and not scored.row.get("related") and scored.scores["bm25"] > 0]
    if typed:
        ceiling = min(typed) * 0.99
        for scored, _level in made:
            if scored is not None and scored.row.get("related"):
                scored.score = min(scored.score, ceiling)
    return made
