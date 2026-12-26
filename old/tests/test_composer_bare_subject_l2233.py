"""L-chat-2233: bare words and tool names hijack the subject (audit-1221 C-12)."""

from __future__ import annotations

import json

from tessellate.entry import manager


def _ask(client, question: str):
    text, events = [], []
    with client.stream("POST", "/chat/stream", json={"question": question, "notes_only": True, "answer_from": "notes"}) as response:
        assert response.status_code == 200
        for line in response.iter_lines():
            if line.strip():
                event = json.loads(line)
                events.append(event)
                if event["type"] == "answer":
                    text.append(event["delta"])
    return "".join(text), events


def test_tool_answer_text_has_no_stray_label(ai_client, session):
    said, events = _ask(ai_client, "turn on memory")
    assert "Show me" not in said, said
    assert any("Show me" in str(e.get("offer")) for e in events), [e for e in events if e["type"] in ("offer", "answer")]


def test_bare_statistics_finds_the_note(ai_client, session):
    manager.create_entry(session, "# Statistics\n\nMidterm is on the 5th, mean 72.")
    session.commit()
    said, _ = _ask(ai_client, "statistics")
    assert "midterm" in said.lower() or "72" in said, said


def test_bare_spanish_finds_the_note(ai_client, session):
    manager.create_entry(session, "# Spanish\n\nClass every Tuesday, verbs chapter 4.")
    session.commit()
    said, _ = _ask(ai_client, "Spanish")
    assert "tuesday" in said.lower() or "verbs" in said.lower(), said
