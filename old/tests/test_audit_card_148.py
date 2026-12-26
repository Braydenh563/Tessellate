"""Behaviour: a confirmed tool call is audited with the model and how it was approved (L-general-148)."""

from __future__ import annotations

from sqlalchemy import select

from tessellate.ai import tools
from tessellate.core.database_models_more import AuditLog


def test_a_pressed_delete_names_model_and_press(client, session):
    made = client.post("/entries", json={"content": "to go"}).json()
    result = tools.execute_tool(session, "delete_note", {"note_id": made["id"]}, model="llama3.2", how="card pressed")
    assert "error" not in result, result
    rows = list(session.scalars(select(AuditLog).where(AuditLog.action == "ai_tool")))
    assert [r.actor for r in rows] == ["ai:delete_note@llama3.2"]
    assert "(card pressed)" in rows[0].detail
