"""L-chat-682 (no longer reproduces on the composer path; this guards it): "Show my open tasks" lists the unticked checklist items by note, not "no reminders waiting"."""

from __future__ import annotations

from tessellate.entry import manager
from tests._clock import SUITE_NOW, pin_clock
from tests.test_composer_route_688 import _ask


def test_open_tasks_are_the_unticked_items(ai_client, session, monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)
    manager.create_entry(session, "# Test checklist\n\n- [ ] check the dock\n- [x] check the menu\n- [ ] check dark mode")
    session.commit()
    for kwargs in ({"use_tools": False, "answer_from": "notes", "notes_only": True},):
        out = _ask(ai_client, "Show my open tasks", **kwargs)
        text = out["text"]
        assert "check the dock" in text and "check dark mode" in text, (kwargs, text)
        assert "check the menu" not in text and "Test checklist" in text and "no reminders" not in text.lower()
