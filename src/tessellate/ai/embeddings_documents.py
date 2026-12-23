"""The embedding of documents, section by section, in the background (L-chat-837).

The notes' pipeline over another table: the split is `chunks.section_chunks`, the encode `embed_many`, the stored
vector and its digest `embeddings`'. `embed_owed` does every document that has no current sections
(`search/document_rows.owed`), committing each, so a stop or a quit loses at most one document's work and the next
pass goes on from there. It is run by `embeddings.backfill_missing` (each start, and a pass asked for in Settings) and,
after a save, by one background thread that waits for the app to be quiet (`nudge`).
"""

from __future__ import annotations

import logging
import threading
import time

from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session

from tessellate.ai import embeddings
from tessellate.ai.chunks import _heading_marks, heading_over, section_chunks
from tessellate.core import jobruns, jobs
from tessellate.core.database import Document, DocumentVector
from tessellate.search import document_rows

logger = logging.getLogger("tessellate.embeddings")

#: Seconds after the last save before its document is embedded: a person typing saves every second or so.
QUIET = 4.0
#: The longest a pass gives way to requests between two encodes.
GIVE_WAY = 2.0
#: How often one pass goes back to a document edited while it was being embedded.
TRIES = 3

#: One pass at a time: the one at the start and the one after a save would embed the same documents.
_one = threading.Lock()
_lock = threading.Lock()
_stop = threading.Event()
_worker: threading.Thread | None = None
#: The notebook `_worker` was started for: another one opened since needs its own.
_worker_db: object = None
_asked_at = 0.0


def section_texts(title: str, content: str) -> tuple[list[tuple[int, int]], list[str]]:
    """A document's spans and what each embeds as: the title and the heading over it, then its words. A page with
    a title and nothing on it is its title."""
    spans = section_chunks(content)
    if not spans:
        return ([(0, 0)], [title]) if title and title != "Untitled" else ([], [])
    marks = _heading_marks(content)
    texts = ["\n".join(part for part in (title[:120], heading_over(content, marks, start)[:120], content[start:end]) if part) for start, end in spans]
    return spans, texts


def _vectors(service, texts: list[str]) -> list | None:  # noqa: ANN001
    """One vector a text, a batch at a time with room for requests between, or None when any could not be made."""
    made: list = []
    for start in range(0, len(texts), embeddings.EMBED_BATCH):
        if start:
            embeddings.wait_for_quiet(GIVE_WAY)
        made += service.embed_many(texts[start : start + embeddings.EMBED_BATCH])
        if any(not embeddings.usable_vector(vector) for vector in made[start:]):
            return None
    return made


def _by_digest(service, session: Session, document_id: int, texts: dict[str, str]) -> dict[str, tuple[bytes, int]] | None:  # noqa: ANN001
    """Each digest's stored vector and its size, the ones the document already has read back and only the rest
    embedded. None when one could not be made."""
    backend = service.backend_id()
    held = select(DocumentVector.digest, DocumentVector.embedding, DocumentVector.dim).where(
        DocumentVector.document_id == document_id, DocumentVector.model_version == backend
    )
    kept = {digest: (blob, dim) for digest, blob, dim in session.execute(held)}
    session.commit()  # the encode below is the long part, and holds no transaction
    missing = [digest for digest in texts if digest not in kept]
    fresh = _vectors(service, [texts[digest] for digest in missing])
    if fresh is None:
        return None
    return {digest: kept[digest] for digest in texts if digest in kept} | {
        digest: (embeddings.vector_to_bytes(vector), int(vector.shape[0])) for digest, vector in zip(missing, fresh, strict=True)
    }


def store_document(service, session: Session, document_id: int) -> bool | None:  # noqa: ANN001
    """Embed one document's sections and put them in place of its old ones. True when they are what it says now, False
    when it changed meanwhile (still owed), None when there is nothing to store or no vector could be made."""
    document = session.get(Document, document_id, populate_existing=True)
    if document is None or not document_rows.has_sections(document):
        return None
    backend, title, content = service.backend_id(), (document.title or "").strip(), document.content or ""
    spans, texts = section_texts(title, content)
    digests = [embeddings._digest(one) for one in texts]
    kept = _by_digest(service, session, document_id, dict(zip(digests, texts, strict=True)))
    if not kept:
        return None
    mine = DocumentVector.document_id == document_id
    #: The delete takes the write lock, so what is read after it cannot change before the commit.
    session.execute(delete(DocumentVector).where(mine))
    now = session.execute(select(Document.title, Document.content, Document.is_private).where(Document.id == document_id, Document.deleted_at.is_(None))).first()
    if now is None or now.is_private:
        session.commit()
        return None
    stale = ((now.title or "").strip(), now.content or "") != (title, content)
    session.execute(insert(DocumentVector), [
        {"document_id": document_id, "ordinal": at, "start": start, "end": end, "stale": stale, "digest": digest,
         "embedding": kept[digest][0], "dim": kept[digest][1], "model_version": backend}
        for at, ((start, end), digest) in enumerate(zip(spans, digests, strict=True))
    ])
    session.commit()
    return not stale


def embed_owed(service, session_factory, run=None, kind: str = "embeddings-backfill") -> int:  # noqa: ANN001
    """Embed every document that is owed it, and say how many were. Honours Stop between documents."""
    if not service.is_ready():
        return 0
    tried: dict[int, int] = {}
    done = 0
    with _one, session_factory() as session:
        while ids := [one for one in document_rows.owed(session, service.backend_id()) if tried.get(one, 0) < TRIES]:
            for at, document_id in enumerate(ids):
                if kind in jobruns.stop_asked or _stop.is_set():
                    return done
                if tried:
                    embeddings.wait_for_quiet(GIVE_WAY)
                stored = store_document(service, session, document_id)
                tried[document_id] = TRIES if stored is None else tried.get(document_id, 0) + 1
                done += bool(stored)
                if run is not None:
                    run.step(at + 1, len(ids), "Reading documents for search by meaning")
    return done


def worker() -> threading.Thread | None:
    return _worker


def nudge() -> None:
    """A document was saved: embed it once the app is quiet. One thread, however many saves."""
    global _worker, _worker_db, _asked_at  # noqa: PLW0603
    from tessellate.core import deps

    try:
        db = deps.peek_db()
        if db is None or not deps.get_embeddings().is_ready():
            return  # the pass at the next start, or when the model has loaded, covers it
    except Exception:  # noqa: BLE001  # no app around the session (a script, a test): nothing to embed with
        logger.debug("no embedder for a saved document", exc_info=True)
        return
    with _lock:
        _asked_at = time.monotonic()
        if _worker is None or _worker_db is not db:
            _stop.clear()
            _worker_db = db
            _worker = jobs.thread("embed-documents", _work, stop=_stop.set)


def _work() -> None:
    from tessellate.core import deps

    #: `peek_db`: a thread the app has shut around must not make it a new data folder.
    db, seen = _worker_db, None
    try:
        while True:
            while (left := _asked_at + QUIET - time.monotonic()) > 0:
                if _stop.wait(left):
                    return
            embeddings.wait_for_quiet(embeddings.WARMUP_MAX_WAIT_SECONDS if QUIET else 0)
            seen = _asked_at
            if _stop.is_set() or deps.peek_db() is not db:
                return
            with jobruns.job_run("embed-documents", title="Reading documents for search by meaning", persist=False) as run:
                done = embed_owed(deps.get_embeddings(), db.session, run, "embed-documents")
                run.result = f"{done} document{'' if done == 1 else 's'} ready for search by meaning"
            with _lock:
                if _asked_at == seen or _worker is not threading.current_thread():
                    return _retire()
    except Exception:  # noqa: BLE001  # top of a worker thread; what is owed is in the table, for the next pass
        logger.warning("couldn't embed a saved document", exc_info=True)
    finally:
        with _lock:
            _retire()


def _retire() -> None:
    """This thread is done (called under `_lock`): the next save starts another."""
    global _worker  # noqa: PLW0603
    if _worker is threading.current_thread():
        _worker = None


def register() -> None:
    """What `document_rows` asks of this module (`ai/wiring.py` calls it for every entry point)."""
    #: Looked up when asked, so a stand-in for `nudge` is the one that runs.
    document_rows.register(nudge=lambda: nudge(), embed_owed=embed_owed)
