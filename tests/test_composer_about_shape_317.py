"""L-chat-317: "what do I know about X" says what you know, the defining note first.

Fable composer audit 2026-12-06: 5 of 5 about-X questions got a chronology
("written from October to early December"), none said a fact from the note
that defines X. Fixed clock: Sunday 6 December 2026, 10:00."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.core import clock
from tessellate.entry import manager
from tests._clock import pin_clock
from tests.test_composer_route_688 import _ask

NOW = datetime(2026, 12, 6, 10, 0)

NOTES = [
    ("Mossy the moss monster\n\nMossy is a small moss monster who lives on the windowsill and likes rain.", "2026-10-20T09:00"),
    ("Plant check\n\nMossy looked a bit brown four days after the heatwave.", "2026-11-02T09:00"),
    ("Watering\n\nMisted mossy twice this week and moved it away from the heater.", "2026-11-10T09:00"),
    ("Sunday\n\nTook mossy to the park and it loved the shade.", "2026-11-18T09:00"),
    ("Repotting\n\nRepotted mossy into a bigger pot with fresh soil.", "2026-11-25T09:00"),
    ("Shelf\n\nMossy sits next to the fern now, both seem happier.", "2026-12-01T09:00"),
    ("Names\n\nIdeas for mossy names: Moss, Mo, Mossimo.", "2026-12-04T09:00"),
    ("Groceries\n\nMilk and eggs.", "2026-11-20T09:00"),
]
PHRASINGS = ["what do I know about mossy", "tell me about mossy", "what have I written about mossy"]


@pytest.fixture(autouse=True)
def _fixed_now(monkeypatch):
    pin_clock(monkeypatch, NOW)
    monkeypatch.setattr(clock, "today", lambda: NOW.date())


@pytest.fixture
def notebook(session):
    made = {}
    for content, when in NOTES:
        entry = manager.create_entry(session, content)
        entry.created_at = entry.updated_at = datetime.fromisoformat(when)
        session.commit()
        manager.record_dates(session, entry, now=entry.created_at)
        session.commit()
        made[content.split("\n", 1)[0]] = entry.id
    return made


@pytest.mark.parametrize("question", PHRASINGS)
def test_the_defining_note_leads_with_its_facts(client, notebook, question):
    out = _ask(client, question, history=[])
    text = out["text"]
    assert "windowsill" in "\n\n".join(text.split("\n\n")[:3]), text
    assert "written from" not in text, text
    first = next(r["note_id"] for e in out["grounding"] for r in e.get("sentences") or [] if r.get("note_id"))
    assert first == notebook["Mossy the moss monster"], (text, first)


GYM = [("Gym routine\n\nMonday push, Wednesday pull, Friday legs.", "2026-09-01T09:00")] + [(f"Gym log {i}\n\nGym session {i}, bench and rows.", f"2026-11-{i + 1:02d}T09:00") for i in range(1, 11)]


def test_a_capped_summary_keeps_the_defining_note(client, session):
    ids = {}
    for content, when in GYM:
        entry = manager.create_entry(session, content)
        entry.created_at = entry.updated_at = datetime.fromisoformat(when)
        session.commit()
        ids[content.split("\n", 1)[0]] = entry.id
    out = _ask(client, "summarise my gym notes", history=[])
    cited = {r.get("note_id") for e in out.get("grounding", []) for r in e.get("sentences") or []}
    assert "Gym routine" in out["text"], out["text"]
