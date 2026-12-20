"""A small seeded notebook and a turn helper for the study slot and settings tests (L-chat-701, 702, 704)."""

from __future__ import annotations

import json

from tessellate.entry import manager
from tests import _ask_set
from tests._clock import pin_clock

CELLS = "# Cells\n\nA mitochondrion is the organelle that releases energy. The nucleus holds the DNA. Ribosomes build proteins. The cell wall is found in plant cells only."
GOLF = "# Golf\n\nMy handicap is 24. Played Northbridge on 12 December and shot 98. Lesson with Sam on 22 December at 4pm."


def seed(session, monkeypatch, *, corpus: bool = False, extra: tuple[str, ...] = ()) -> None:
    pin_clock(monkeypatch, _ask_set.NOW)
    for note in (_ask_set.NOTES if corpus else ()) or (CELLS, GOLF):
        manager.create_entry(session, note)
    for note in extra:
        manager.create_entry(session, note)
    session.commit()


def turn(client, question: str, history: list[dict]) -> dict:
    """One chat turn: its text and chips; the turn is appended to `history` as the page sends it back."""
    with client.stream("POST", "/chat/stream", json={"question": question, "history": history}) as response:
        events = [json.loads(line) for line in response.iter_lines() if line.strip()]
    text = "".join(e.get("delta", "") for e in events if e.get("type") == "answer")
    asks = [a for e in events if e.get("type") == "offer" for a in (e["offer"] or {}).get("asks") or []]
    history.append({"question": question, "answer": text})
    return {"text": text, "asks": asks}
