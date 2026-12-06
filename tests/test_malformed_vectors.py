"""One malformed embedding blob must not take down the retrieval matrix.

Owner's Windows log, 2026-11-30: `np.frombuffer(blob, dtype="float32")` in
`search/engine.py` raised "buffer size must be a multiple of element size" on
one row, so `warm_vectors` failed and every caller of `current_matrix` (tidy's
meaning centroids, the janitor) went down with it, while the backfill said
"Every note already has a vector". A blob whose length is not a whole number of
float32s (or is empty) is skipped, logged once, and counted as missing so the
backfill embeds that note again. The write side refuses an empty vector, which
is how an empty blob got stored (an embedding backend answering `[]`).
"""
from __future__ import annotations

import json

import numpy as np
import pytest
from sqlalchemy import select, update

from tessellate.ai import embeddings
from tessellate.core.database import EmbeddingRecord, Entry
from tessellate.search import engine


def _note(session, content):
    entry = Entry(content=content, tags=json.dumps([]))
    session.add(entry)
    session.commit()
    return entry


@pytest.fixture()
def broken(session, fake_embeddings):
    """Four embedded notes, then one blob cut to 3 bytes and one emptied."""
    engine._malformed_logged.clear()
    made = [_note(session, text) for text in ("a joke", "a recipe", "a meeting", "a pun")]
    for entry in made:
        assert fake_embeddings.store_for_entry(session, entry)
    session.execute(update(EmbeddingRecord).where(EmbeddingRecord.entry_id == made[0].id).values(embedding=b"\x00\x01\x02"))
    session.execute(update(EmbeddingRecord).where(EmbeddingRecord.entry_id == made[1].id).values(embedding=b""))
    session.commit()
    return made


def test_warm_vectors_skips_a_malformed_blob(session, fake_embeddings, broken, caplog):
    engine.warm_vectors(session, fake_embeddings.backend_id())
    matrix = engine.current_matrix(session, fake_embeddings.backend_id())
    assert matrix is not None
    live = {entry_id for entry_id in matrix.ids}
    assert broken[0].id not in live and broken[1].id not in live
    assert {broken[2].id, broken[3].id} <= live
    assert str(broken[0].id) in caplog.text


def test_the_malformed_entry_is_logged_once(session, fake_embeddings, broken, caplog):
    engine.warm_vectors(session, fake_embeddings.backend_id())
    engine.warm_vectors(session, fake_embeddings.backend_id())
    lines = [r for r in caplog.records if "malformed" in r.getMessage() and f" {broken[0].id}" in r.getMessage()]
    assert len(lines) == 1


def test_backfill_counts_malformed_rows_as_missing(session, fake_embeddings, broken):
    fixed = embeddings.backfill_missing(fake_embeddings, lambda: session)
    assert fixed == 2
    for entry in broken[:2]:
        blob = session.scalar(select(EmbeddingRecord.embedding).where(EmbeddingRecord.entry_id == entry.id))
        assert blob and len(blob) % 4 == 0


def test_an_empty_vector_is_never_stored(session, fake_embeddings, monkeypatch):
    entry = _note(session, "nothing comes back")
    monkeypatch.setattr(fake_embeddings, "embed_text", lambda text: np.zeros((0,), dtype="float32"))
    assert fake_embeddings.store_for_entry(session, entry) is False
    assert session.scalar(select(EmbeddingRecord).where(EmbeddingRecord.entry_id == entry.id)) is None


def test_vector_from_blob():
    assert embeddings.vector_from_blob(b"") is None
    assert embeddings.vector_from_blob(b"\x00\x01\x02") is None
    assert embeddings.vector_from_blob(None) is None
    out = embeddings.vector_from_blob(np.array([1.0, 2.0], dtype="float32").tobytes())
    assert out is not None and out.shape == (2,)
