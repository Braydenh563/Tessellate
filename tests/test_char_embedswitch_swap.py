"""Characterisation of embedswitch._swap (complexity seed L-world-class-916):
which staged vectors go live, what is redone afterwards and what a failed paragraph pass does."""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import select

from tessellate.ai import embeddings
from tessellate.core import deps, embedswitch
from tessellate.core.database import EmbeddingRecord, Entry, StagedEmbedding, stamp
from tessellate.core.database_models_more import AuditLog

TARGET = "fake:new-model"


class _Live:
    def __init__(self):
        self.adopted = []
        self.redone = []
        self.chunked = []
        self.fail_chunks_for = set()

    def adopt(self, target):
        self.adopted.append(target)

    def store_for_entries(self, session, entries):
        self.redone.append(sorted(e.id for e in entries))

    def _store_chunks(self, session, entry, record):
        if entry.id in self.fail_chunks_for:
            raise RuntimeError("no paragraphs")
        self.chunked.append((entry.id, record.model_version))


class _Models:
    def __init__(self):
        self.set = []

    def set_embedding_backend(self, backend, model):
        self.set.append((backend, model))


@pytest.fixture()
def rig(app_state, session, monkeypatch):
    embedswitch.reset_for_tests()
    models = _Models()
    monkeypatch.setattr(deps, "get_model_manager", lambda: models)
    monkeypatch.setattr(embeddings, "paragraph_chunks", lambda text: ["a", "b"] if text.startswith("long") else ["a"])

    def entry(content, **kw):
        row = Entry(content=content, **kw)
        session.add(row)
        session.commit()
        return row

    def stage(row, version=TARGET):
        session.add(StagedEmbedding(entry_id=row.id, embedding=b"\x00" * 8, dim=2, model_version=version))
        session.commit()

    yield app_state, session, models, entry, stage
    embedswitch.reset_for_tests()


def _swap(live, target="T"):
    embedswitch._swap(deps.get_db(), live, target, TARGET, "ollama", "m")


def _records(session):
    session.expire_all()
    return {r.entry_id: r.model_version for r in session.scalars(select(EmbeddingRecord))}


def test_only_live_public_staged_notes_replace_the_old_vectors_in_one_swap(rig):
    _, session, models, entry, stage = rig
    kept, binned, secret, unstaged = entry("long kept"), entry("gone", is_deleted=True), entry("s", is_private=True), entry("plain")
    old = entry("old")
    session.add(EmbeddingRecord(entry_id=old.id, embedding=b"\x00" * 8, dim=2, model_version="old-model"))
    session.commit()
    for row in (kept, binned, secret):
        stage(row)
    live = _Live()
    _swap(live)
    assert _records(session) == {kept.id: TARGET}
    assert session.scalars(select(StagedEmbedding)).first() is None
    assert models.set == [("ollama", "m")] and live.adopted == ["T"]
    logged = [a for a in session.scalars(select(AuditLog)) if a.entity_type == "preferences"]
    assert [a.detail for a in logged] == [f"embedding model -> {TARGET}"]
    assert unstaged.id not in _records(session)


def test_unstaged_and_edited_notes_are_redone_and_long_unchanged_ones_get_paragraphs(rig):
    _, session, _, entry, stage = rig
    long_ok, edited, never, short = entry("long ok"), entry("long edited"), entry("long never"), entry("short")
    for row in (long_ok, edited, short):
        stage(row)
    session.refresh(edited)
    edited.updated_at = stamp() + timedelta(hours=1)
    session.commit()
    live = _Live()
    _swap(live)
    assert live.redone == [sorted([edited.id, never.id])]
    assert live.chunked == [(long_ok.id, TARGET)]
    state = embedswitch._state
    assert (state.phase, state.total, state.done) == ("paragraphs", 3, 3)


def test_a_batch_is_the_redo_size_and_the_counts_follow_it(rig, monkeypatch):
    _, session, _, entry, _ = rig
    monkeypatch.setattr(embedswitch, "BATCH", 2)
    rows = [entry(f"n{i}") for i in range(5)]
    live = _Live()
    _swap(live)
    assert [len(batch) for batch in live.redone] == [2, 2, 1]
    assert sorted(i for batch in live.redone for i in batch) == sorted(r.id for r in rows)
    assert embedswitch._state.done == embedswitch._state.total == 5


def test_a_paragraph_failure_is_logged_and_does_not_undo_the_swap(rig, caplog):
    _, session, _, entry, stage = rig
    first, second = entry("long first"), entry("long second")
    stage(first)
    stage(second)
    live = _Live()
    live.fail_chunks_for = {first.id}
    with caplog.at_level("WARNING", logger="tessellate.embedswitch"):
        _swap(live)
    assert _records(session) == {first.id: TARGET, second.id: TARGET}
    assert live.chunked == [(second.id, TARGET)]
    assert [r.getMessage() for r in caplog.records] == [f"couldn't store paragraph vectors for entry {first.id}"]
    assert embedswitch._state.done == 2


def test_a_stop_before_the_swap_changes_nothing(rig):
    _, session, models, entry, stage = rig
    row = entry("long x")
    stage(row)
    embedswitch._state.cancel_requested = True
    with pytest.raises(embedswitch._Stopped):
        _swap(_Live())
    assert session.scalars(select(StagedEmbedding)).first() is not None and models.set == []
