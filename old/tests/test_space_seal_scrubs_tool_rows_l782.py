"""Runs the endpoints and reads the database file: sealing a note by space takes its words out of earlier tool-call audit rows (L-general-782)."""

from __future__ import annotations

import json

from tests.test_private_spaces import SECRET, _db_text, _in, _space, _unlock, signed_in  # noqa: F401

from tessellate.core import deps
from tessellate.core.database_models_more import AuditLog


def _tool_row(note_id: int) -> None:
    with deps.get_db().session() as session:
        session.add(AuditLog(action="ai_tool", entity_type="note", detail=f"edit_note {json.dumps({'note_id': note_id, 'content': SECRET})}",
                             payload={"note_ids": [note_id]}, actor="ai"))
        session.commit()


def test_marking_a_space_private_scrubs_its_notes_tool_rows(signed_in):  # noqa: F811
    space = _space(signed_in, "Garage", private=False)
    note = signed_in.post("/entries", json={"content": SECRET}, headers=_in(signed_in, space)).json()["id"]
    _tool_row(note)
    assert SECRET in _db_text()
    assert signed_in.put(f"/spaces/{space}/private", json={"private": True}).status_code == 200
    assert SECRET not in _db_text()


def test_moving_a_note_into_a_private_space_scrubs_its_tool_rows(signed_in):  # noqa: F811
    space = _space(signed_in, "Vault", private=True)
    assert _unlock(signed_in).status_code == 200
    note = signed_in.post("/entries", json={"content": SECRET}).json()["id"]
    _tool_row(note)
    assert SECRET in _db_text()
    assert signed_in.post(f"/spaces/{space}/move-notes", json={"ids": [note]}).status_code == 200
    assert SECRET not in _db_text()
