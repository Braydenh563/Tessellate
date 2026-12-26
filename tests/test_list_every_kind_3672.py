"""A "list" ask looks past notes: documents and reminders too (L-chat-3672)."""

import pytest

from tessellate.entry import manager

from tests._ask_set import _ask


@pytest.mark.parametrize("ask", ["list everything about my workout", "list my workout stuff", "show me all my workout things"])
def test_a_list_ask_names_documents_and_reminders_beside_notes(client, session, ask):
    manager.create_entry(session, "Workout plan: squat 3x5")
    session.commit()
    client.post("/documents", json={"title": "Workout log", "content": "Deadlift 100kg"})
    client.post("/reminders", json={"text": "workout with Sam", "due_at": "2099-12-28T09:00:00"})
    text = _ask(client, ask, [])["text"]
    for named in ("Workout plan", "[**Workout log**](#/docs/", "[workout with Sam](#/reminders/"):
        assert named in text, text
