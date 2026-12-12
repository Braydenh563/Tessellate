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
    assert composer_amounts._amount(2235) == "2,235"  # noqa: SLF001
    assert composer_amounts._amount(45) == "45"  # noqa: SLF001


def test_tied_categories_are_said_together(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    for category, body in (("Work", "Sent the Q4 draft."), ("Work", "Planned the launch."), ("Journal", "Slept well."), ("Journal", "Long walk by the river.")):
        manager.create_entry(session, body, category, tags=[])
    session.commit()
    said = _chat(client, "summarise my week")["text"]
    assert "then **" not in said, said
    assert "(two each)" in said, said
