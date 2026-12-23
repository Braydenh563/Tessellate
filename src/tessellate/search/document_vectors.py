"""Documents found by meaning, in sections (L-chat-837): which are owed a vector, and which are nearest a query.

A document's sections are embedded in the background (`ai/embeddings_documents.py`) into `document_vectors`, and
read from the matrix the notes' paragraphs are kept in (`search/chunks.py`, `DOCUMENTS`).

**An edit marks, the background embeds.** The flush that saves a document's new words marks its rows `stale` in the
same transaction: a stale row answers no search, so no search shows a section that is no longer there, and "stale or
none" is the whole record of what is owed, which a quit in the middle cannot lose. The rows stay until they are
replaced, so a section that did not change keeps its vector.

**A private document has no rows.** The flush that seals one deletes them (the database overwrites what it deletes)
and the commit clears them from memory. Code files and diagrams have none either (`index_kinds._document_kind`): a
vector of syntax is near every other file of the language.
"""

from __future__ import annotations

import importlib
import logging

from sqlalchemy import event, text
from sqlalchemy import inspect as sa_inspect
from sqlalchemy.orm import Session

from tessellate.core import deps, filetypes
from tessellate.core.database import Document
from tessellate.search import chunks, matrix_hooks
from tessellate.search.index_kinds import _document_kind

logger = logging.getLogger(__name__)

#: What a commit has to do for the documents its flushes touched: `{"owed": bool, "gone": set of ids}`.
_INFO = "document_vectors"


def has_sections(document: Document) -> bool:
    return not document.is_private and _document_kind(document.file_type) == "document"


def _write(connection, ids: set, sql: str) -> None:  # noqa: ANN001
    for document_id in ids:
        connection.exec_driver_sql(sql, (document_id,))


def _changed(doc: object) -> tuple[bool, ...]:
    """What an edited document's flush means for its sections: (they go, they are out of date, it is owed a pass).
    Nothing for any other row."""
    if not isinstance(doc, Document):
        return ()
    attrs = sa_inspect(doc).attrs
    moved = {name for name in ("title", "content", "is_private", "file_type", "deleted_at") if attrs[name].history.has_changes()}
    if not has_sections(doc):
        return bool(moved & {"is_private", "file_type"}), False, False
    return False, bool(moved & {"title", "content"}), bool(moved)


@event.listens_for(Session, "after_flush")
def _mark(session: Session, _flush_context) -> None:  # noqa: ANN001
    """Raw SQL through the flush's own connection, as `index._index_on_flush` writes the words."""
    gone = {doc.id for doc in session.deleted if isinstance(doc, Document)}
    owed = {doc.id for doc in session.new if isinstance(doc, Document) and has_sections(doc)}
    stale = set()
    for doc in session.dirty:
        for ids, hit in zip((gone, stale, owed), _changed(doc), strict=False):
            ids |= {doc.id} if hit else set()
    if not (gone or owed):
        return
    try:
        _write(session.connection(), gone, "DELETE FROM document_vectors WHERE document_id = ?")
        _write(session.connection(), stale, "UPDATE document_vectors SET stale = 1 WHERE document_id = ?")
    except Exception:  # noqa: BLE001
        if gone:  # a private document must not keep them: the save is refused, not half made
            raise
        logger.warning("could not mark a document's sections", exc_info=True)
        return
    left = session.info.setdefault(_INFO, {"owed": False, "gone": set()})
    left["owed"] = left["owed"] or bool(owed)
    left["gone"] |= gone


@event.listens_for(Session, "after_commit")
def _after_commit(session: Session) -> None:
    left = session.info.pop(_INFO, None)
    if left is None:
        return
    if left["gone"]:
        chunks.forget_owners(chunks.DOCUMENTS, left["gone"])
    if left["owed"]:
        #: Named, not imported: the embedder is above this package.
        importlib.import_module("tessellate.ai.embeddings_documents").nudge()


@event.listens_for(Session, "after_rollback")
def _after_rollback(session: Session) -> None:
    session.info.pop(_INFO, None)


def _wanted() -> str:
    """The documents that have sections, as SQL: ordinary, not in the bin, no code or diagram, and saying something."""
    left_out = ", ".join(f"'{ft.ext}'" for ft in filetypes.FILE_TYPES if _document_kind(ft.ext) != "document")
    return (
        "d.is_private = 0 AND d.deleted_at IS NULL "
        f"AND COALESCE(d.file_type, 'md') NOT IN ({left_out}) "
        "AND (trim(d.content, ' ' || char(9, 10, 13)) != '' OR trim(d.title) NOT IN ('', 'Untitled'))"
    )


_READY = "EXISTS (SELECT 1 FROM document_vectors v WHERE v.document_id = d.id AND v.stale = 0 AND v.model_version = :backend)"


def owed(session: Session, backend_id: str) -> list[int]:
    """The documents with no sections of this model or whose words changed since, the newest first."""
    sql = f"SELECT d.id FROM documents d WHERE NOT {_READY} AND {_wanted()} ORDER BY d.updated_at DESC, d.id DESC"  # noqa: S608
    return [int(row[0]) for row in session.execute(text(sql), {"backend": backend_id})]


def counts(session: Session, backend_id: str | None) -> dict:
    """For Settings: how many documents a search by meaning can cover, and how many it does."""
    sql = f"SELECT count(*), total({_READY}) FROM documents d WHERE {_wanted()}"  # noqa: S608
    documents, ready = session.execute(text(sql), {"backend": backend_id or ""}).one()
    return {"documents": int(documents), "documents_ready": int(ready)}


def start_again(session: Session) -> None:
    """A re-index: every document is owed its sections afresh, and the background job starts on them."""
    session.execute(text("DELETE FROM document_vectors"))
    session.commit()
    importlib.import_module("tessellate.ai.embeddings_documents").nudge()


def drop_orphans(session: Session) -> int:
    """Rows whose document is gone, or is private however it became so."""
    sql = "DELETE FROM document_vectors WHERE document_id NOT IN (SELECT id FROM documents WHERE is_private = 0)"
    return session.execute(text(sql)).rowcount or 0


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
        manager = importlib.import_module("tessellate.search.search_manager")
        embeddings = deps.get_embeddings()
        vector = manager.query_vector(embeddings, words) if embeddings.is_ready() else None
        return list(nearest(session, vector, embeddings.backend_id(), manager.configured_thresholds()[0])) if vector is not None else []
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
