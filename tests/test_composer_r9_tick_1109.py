"""R9-9: "tick the first one" after a task list acts on the task the list showed, in Chat.
Seed: `tests/_seed_r9_1109.py`."""

from __future__ import annotations

import tests._seed_r9_1109 as sd


def test_tick_the_first_one_names_the_listed_task(client, session, monkeypatch):
    sd.seed(session)
    go = sd.asker(client, monkeypatch, chat=True)
    listing = go("what's on my todo")[0]
    text, _events = go("tick the first one", history=[{"question": "what's on my todo", "answer": listing}])
    #: The list leads with what is promised since 2026-12-26, so its first one is Mum's lift and no longer the oat milk.
    assert "- **Mum**: drive her" in listing, listing
    assert "drive her" in text.lower() and "Which one" not in text, text
    shown = [{"question": "what's on my todo", "answer": listing}]
    #: The list opens with what is owed: "**Mum**: drive her" is the job, not the person it names.
    for place, item in (("second", "buy a birthday present"), ("third", "oat milk")):
        text, _events = go(f"tick the {place} one", history=shown)
        assert item in text.lower() and "which one" not in text.lower(), (place, text)
