"""Documents found by meaning, in sections (L-chat-837): which are nearest a query.

A document's sections are embedded in the background (`ai/embeddings_documents.py`) into `document_vectors`, and
read from the matrix the notes' paragraphs are kept in (`search/chunks.py`, `DOCUMENTS`).
What marks a section out of date, and what is owed one, is `document_rows.py`.
"""

from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from tessellate.core import deps
from tessellate.search import chunks, document_rows, matrix_hooks, search_manager

logger = logging.getLogger(__name__)

document_rows.register(forget=lambda gone: chunks.forget_owners(chunks.DOCUMENTS, gone))


def nearest(session: Session, vector, backend_id: str, floor: float, have: set[int] = frozenset()) -> dict[int, chunks.Best]:  # noqa: ANN001
    """`{document id: its best section}` for the documents nearest a query, best first, past the bar a note must pass
    (`engine._nearest_by_meaning`): the floor, and well clear of this query's scores over every document."""
    import numpy as np

    if not chunks.ENABLED:
        return {}
    try:
        engine = matrix_hooks.engine()
        owners, scores, where = chunks.best_of_each(session, vector, backend_id, chunks.DOCUMENTS)
        if not len(owners):
            return {}
        spread = float(scores.mean() + engine.MEANING_Z * scores.std()) if len(owners) >= engine.MEANING_MIN_NOTES else engine.MEANING_SMALL_NOTEBOOK
        order = np.argsort(-scores, kind="stable")[: engine.MEANING_EXTRA + len(have)]
        ids = [int(owners[at]) for at in order if float(scores[at]) >= max(floor, spread) and int(owners[at]) not in have]
        return {one: where(one) for one in ids[: engine.MEANING_EXTRA]}
    except Exception:  # noqa: BLE001  # a refinement, never a failed search
        logger.debug("documents by meaning skipped", exc_info=True)
        return {}


def cosines(session: Session, vector, backend_id: str, wanted: list[int]) -> dict[tuple[str, int], float]:  # noqa: ANN001
    """`{("document", id): cosine of its best section}` for the documents a search already has."""
    if not wanted or not chunks.ENABLED:
        return {}
    try:
        import numpy as np

        owners, scores, _where = chunks.best_of_each(session, vector, backend_id, chunks.DOCUMENTS)
        held = np.isin(owners, wanted)
        return {("document", one): score for one, score in zip(owners[held].tolist(), scores[held].tolist(), strict=True)}
    except Exception:  # noqa: BLE001  # see `nearest`
        logger.debug("documents' scores skipped", exc_info=True)
        return {}


def near_words(session: Session, words: str) -> list[int]:
    """The documents nearest some words, best first, for a reader with no vector of its own; none with the model off."""
    try:
        embeddings = deps.get_embeddings()
        vector = search_manager.query_vector(embeddings, words) if embeddings.is_ready() else None
        return list(nearest(session, vector, embeddings.backend_id(), search_manager.configured_thresholds()[0])) if vector is not None else []
    except Exception:  # noqa: BLE001  # see `nearest`
        logger.debug("documents by meaning skipped", exc_info=True)
        return []


def sections(session: Session, document_id: int, vector, backend_id: str, limit: int) -> list[tuple[int, int]]:  # noqa: ANN001
    """The spans of one document's sections nearest a query, best first; none when it has no current rows."""
    import numpy as np

    from tessellate.ai.embeddings_pairs import cosine_similarity
    from tessellate.core.database import DocumentVector as V

    rows = session.query(V.start, V.end, V.embedding).filter(V.document_id == document_id, V.model_version == backend_id, V.stale.is_(False)).all()
    scored = [(cosine_similarity(np.asarray(vector), kept), start, end) for start, end, blob in rows if (kept := chunks.vector_from_blob(blob)) is not None]
    return [(start, end) for _score, start, end in sorted(scored, key=lambda row: -row[0])[:limit]]
