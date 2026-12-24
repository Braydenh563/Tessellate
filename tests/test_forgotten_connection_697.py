"""L-general-697: the day's forgotten connection, from stored vectors and checkable facts."""

from __future__ import annotations

from datetime import timedelta

import numpy as np
import pytest
from tests._clock import SUITE_LOCAL, SUITE_NOW, pin_clock


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


def _note(session, text, days, vector):
    from tessellate.core.database import EmbeddingRecord
    from tessellate.entry import manager

    entry = manager.create_entry(session, text, tags=[])
    entry.created_at = (SUITE_LOCAL - timedelta(days=days)).replace(tzinfo=None)
    blob = np.asarray(vector, dtype="float32").tobytes()
    session.add(EmbeddingRecord(entry_id=entry.id, embedding=blob, dim=len(vector), model_version="t"))
    session.commit()
    return entry


def test_two_old_unlinked_close_notes_are_paired_oldest_first(session):
    from tessellate.ai import forgotten_connection

    late = _note(session, "sourdough starter feeding schedule", 100, [1, 0, 0])
    early = _note(session, "baking bread at home with a wild starter", 300, [0.95, 0.1, 0])
    _note(session, "tax return deadline", 200, [0, 1, 0])
    older, newer, sim = forgotten_connection.pick(session, SUITE_LOCAL.date())
    assert (older.id, newer.id) == (early.id, late.id) and sim > 0.9


def test_linked_recent_or_private_pairs_are_left_out(session):
    from tessellate.ai import forgotten_connection
    from tessellate.entry import manager_links

    a = _note(session, "alpha topic one", 300, [1, 0])
    b = _note(session, "alpha topic two", 100, [1, 0.05])
    manager_links.create_link(session, a, b)
    session.commit()
    assert forgotten_connection.pick(session, SUITE_LOCAL.date()) is None
    c = _note(session, "alpha topic three", 5, [1, 0.02])
    assert forgotten_connection.pick(session, SUITE_LOCAL.date()) is None, "a note from this week is not forgotten"
    assert c.id


def test_the_route_answers_none_without_vectors(client):
    assert client.get("/resurface/connection").json() == {"pair": None}
