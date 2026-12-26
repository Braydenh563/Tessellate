"""Confirming an insight whose notes are gone is a 422, never a 500 (FK failure)."""

from __future__ import annotations

from sqlalchemy import func, select

from tessellate.core import deps
from tessellate.core.database import AuditLog, DerivedFact


def _rows():
    session = deps.get_db().session()
    try:
        return session.scalar(select(func.count()).select_from(DerivedFact)), session.scalar(select(func.count()).select_from(AuditLog))
    finally:
        session.close()


def test_confirm_with_note_ids_that_do_not_exist_is_a_422(client):
    before = _rows()
    reply = client.post("/insights/confirm", json={"rule": "-1", "text": "-1", "note_ids": [-1], "slots": {}})
    assert reply.status_code == 422, reply.text
    assert "note" in reply.json()["detail"].lower()
    assert _rows() == before, "nothing half-written"


def test_confirm_with_a_deleted_note_is_a_422(client):
    note = client.post("/entries", json={"content": "gym on monday"}).json()
    gone = client.delete(f"/entries/{note['id']}")
    assert gone.status_code in (200, 204)
    reply = client.post("/insights/confirm", json={"rule": "recurrence", "text": "gym", "note_ids": [note["id"]], "slots": {}})
    assert reply.status_code == 422, reply.text
