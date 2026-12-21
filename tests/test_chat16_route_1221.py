"""Chat worker 16 (2026-12-21): multi-turn rows through /chat/stream."""

from __future__ import annotations

import json

from tessellate.entry import manager


def _stream(client, question: str, history: list | None = None) -> list[dict]:
    body = {"question": question, "use_tools": True, "history": history or []}
    with client.stream("POST", "/chat/stream", json=body) as response:
        return [json.loads(line) for line in response.iter_lines() if line.strip()]


def _said(events: list[dict]) -> str:
    return "".join(e.get("delta", "") for e in events if e.get("type") == "answer")


def _turns(*pairs: tuple[str, str]) -> list[dict]:
    return [{"question": q, "answer": a} for q, a in pairs]


HISTORY = _turns(("pin the golf note", "Pinned “Golf”."), ("unpin it", "Unpinned “Golf”."))


def test_a_named_note_replaces_the_carried_subject(client, session):
    """L-chat-764: 'bin the note about chess' after 'unpin it' searched 'Golf note about chess'."""
    manager.create_entry(session, "# Golf\n\nPlay golf on Sunday.")
    session.commit()
    said = _said(_stream(client, "bin the note about chess", HISTORY))
    assert "Golf" not in said and "“chess”" in said, said
    manager.create_entry(session, "# Chess club\n\nChess club meets on Fridays.")
    session.commit()
    said = _said(_stream(client, "bin the note about chess", HISTORY))
    assert "Chess club" in said and "Golf" not in said, said
