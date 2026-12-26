"""Composer audit 2026-12-12 row 22 (L-chat-491), the rest: a total says its
thousands as money does ("2,235", not "2235" beside "$2,235"), and two
categories at the same count are one place ("Work and Journal (two each)"),
not a first and a "then". Fixed clock."""

from __future__ import annotations

from tessellate.ai import composer_amounts
from tessellate.entry import manager
from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import NOW, _chat


def test_a_total_has_its_thousands_separator():
    assert composer_amounts.money_in()(2235) == "2,235"
    assert composer_amounts.money_in()(45) == "45"
    assert composer_amounts.money_in("# Paint\nPrimer £18.50\nBrushes £9.50")(2235) == "£2,235"


def test_tied_categories_are_said_together(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    for category, body in (("Work", "Sent the Q4 draft."), ("Work", "Planned the launch."), ("Journal", "Slept well."), ("Journal", "Long walk by the river.")):
        manager.create_entry(session, body, category, tags=[])
    session.commit()
    said = _chat(client, "summarise my week")["text"]
    assert "then **" not in said, said
    assert "(two each)" in said, said


def test_also_says_each_fact_as_its_own_sentence(client, session, monkeypatch):
    """Row 20 (L-chat-489), in part: "**Also:** Booked for 18 November at 10:30; Costs $220." joined two sentences with "; Capital"."""
    pin_clock(monkeypatch, NOW)
    manager.create_entry(session, "Dentist said I need a filling. Booked for 18 November at 10:30. Costs $220.", "Health", tags=["dentist"])
    session.commit()
    said = _chat(client, "tell me about the dentist")["text"]
    assert "; Costs" not in said and "; Booked" not in said, said
    assert "Costs $220." in said, said


def test_read_a_list_note_says_the_list_whole(client, session, monkeypatch):
    """Row 20 (L-chat-489): "read my goals" split four goals into a lead, an Also and a stray line, and dropped one."""
    pin_clock(monkeypatch, NOW)
    manager.create_entry(session, "# Goals\n\n- Deadlift 120kg\n- Read 20 books\n- Save $5,000 for Japan\n- Run a half marathon", "Goals", tags=["goals"])
    session.commit()
    said = _chat(client, "read my goals")["text"]
    assert "**Also:**" not in said, said
    for goal in ("Deadlift 120kg", "Read 20 books", "Save $5,000 for Japan", "Run a half marathon"):
        assert goal in said, said
