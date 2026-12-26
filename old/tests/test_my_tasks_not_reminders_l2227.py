"""L-chat-2227: "what are my tasks" answered "You have no reminders waiting".

Tasks are the notes' checklist lines (`composer_plan._LEFT`); reminders are their own list."""

from __future__ import annotations

import json

import pytest

from tessellate.entry import manager


def _ask(client, question: str) -> str:
    text = []
    with client.stream("POST", "/chat/stream", json={"question": question, "notes_only": True, "answer_from": "notes"}) as response:
        assert response.status_code == 200
        for line in response.iter_lines():
            if line.strip():
                event = json.loads(line)
                if event["type"] == "answer":
                    text.append(event["delta"])
    return "".join(text)


@pytest.mark.parametrize("question", ["what are my tasks", "what are my open tasks", "what's on my to-dos"])
def test_my_tasks_are_the_notes_checklists_not_reminders(ai_client, session, question):
    manager.create_entry(session, "# Groceries\n\n- [ ] buy milk\n- [x] eggs\n- [ ] bread")
    session.commit()
    said = _ask(ai_client, question)
    assert "reminder" not in said.lower(), said
    assert "milk" in said.lower(), said
