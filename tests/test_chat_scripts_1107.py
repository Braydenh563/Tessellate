"""L-chat-1107: the scripted multi-turn conversations (`tests/_chat_scripts.py`) graded turn by turn,
model off, with the frames the app sent back. Floors per kind only rise. Model on runs against the fake
transport, whose canned reply grades nothing, so its shares wait on a real model (LEDGER)."""

from __future__ import annotations

from tests import _chat_scripts
from tests._clock import pin_clock

#: Measured 2026-12-21: 39 of 39.
FLOORS = {"follow": 18, "slot": 4, "correct": 5, "signoff": 3, "vague": 4, "act": 5}


def test_scripted_conversations_hold_their_floors(client, session, monkeypatch):
    pin_clock(monkeypatch, _chat_scripts.NOW)
    rows = _chat_scripts.run(client, session)
    scores = _chat_scripts.scores(rows)
    missed = [f"{r['kind']}: {r['ask']} -> {r['text'][:90]}" for r in rows if not r["right"]]
    low = {kind: got for kind, (got, _n) in scores.items() if got < FLOORS.get(kind, 0)}
    assert not low, f"below floor {low}; missed: {missed}"
    assert set(FLOORS) <= set(scores), scores
