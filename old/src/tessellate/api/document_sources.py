"""The documents an answer reads by meaning, and the line a citation of a document opens at (L-chat-837).

`chat_pool._matched_rows` brings in a document whose words hold the question's. This adds the ones only meaning finds,
as the sections nearest the question and not the whole text, so a long document takes no more of the prompt than a note.
"""

from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from tessellate.entry import study_sets
from tessellate.core import deps
from tessellate.entry import manager
from tessellate.repo import documents as documents_repo
from tessellate.search import document_vectors, search_manager

logger = logging.getLogger(__name__)

#: Documents meaning alone may add to an answer, and the sections of each that are read.
MEANING_DOCUMENTS = 2
SECTIONS_READ = 3


def by_meaning(session: Session, question: str, skip: set[tuple[str, int]]) -> list[dict]:
    """The documents nearest the question in meaning, past the bar a search holds them to; `skip` is what is in already.
    None while the search model is off or still loading."""
    if not (question or "").strip():
        return []
    try:
        embeddings = deps.get_embeddings()
        vector = search_manager.query_vector(embeddings, question) if embeddings.is_ready() else None
        floor, _margin = search_manager.configured_thresholds()
        if vector is None:
            return []
        backend = embeddings.backend_id()
        near = document_vectors.nearest(session, vector, backend, floor, {one for kind, one in skip if kind == "document"})
        rows = []
        for document_id in near:
            document = documents_repo.find(session, document_id)
            if document is None or document.deleted_at is not None or document.is_private or document.archived_at or study_sets.marked(document):
                continue
            rows.append(_row(session, document, document_vectors.sections(session, document_id, vector, backend, SECTIONS_READ)))
        return rows[:MEANING_DOCUMENTS]
    except Exception:  # noqa: BLE001  # a model failure leaves what the words found
        logger.debug("documents by meaning: words only", exc_info=True)
        return []


def _row(session: Session, document, spans: list[tuple[int, int]]) -> dict:  # noqa: ANN001
    """`chat_pool._document_row`'s shape over the sections, in the document's order. `sections` is `(where one starts in
    `content`, the document's line there)`, which is how a citation of this row finds its line."""
    text, content, at = document.content or "", f"{document.title}\n\n", []
    for start, end in sorted(spans):
        at.append((len(content), text.count("\n", 0, start) + 1))
        content += f"{text[start:end]}\n\n"
    return {
        "id": document.id, "content": content.rstrip(), "sections": at, "category": "Document", "kind": "document",
        "created_at": document.created_at.isoformat() if document.created_at else None,
        "from_outside": bool(manager.document_came_from_outside(session, document.id)),
        "attached": False, "connected": False, "match_info": None,
    }


def line_of(note: dict, row: dict) -> int:
    """The document's own line (from 1) that a grounding row's passage is on, 0 when unknown: in the passage, the
    line holding the most of the words it was matched on, as a passage may start a sentence or two before them."""
    content, start, end = str(note.get("content") or ""), row.get("start"), row.get("end")
    head = content.find("\n\n")
    if start is None or not end or head < 0:
        return 0
    terms, best, at = [str(term).lower() for term in row.get("terms") or ()], (0, 0), int(start)
    for line in content[at : int(end)].splitlines(keepends=True):
        if line.strip():
            held = sum(term in line.lower() for term in terms)
            best = max(best, (held + 1, at), key=lambda pair: pair[0])
        at += len(line)
    #: A whole document's row is its title, a blank line and its text.
    under = [pair for pair in note.get("sections") or [(head + 2, 1)] if pair[0] <= best[1]]
    return under[-1][1] + content.count("\n", under[-1][0], best[1]) if best[0] and under else 0
