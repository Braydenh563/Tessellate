"""L-general-4804: nothing on the subject in the window is said, not filled with another note."""

from __future__ import annotations

from datetime import timedelta

import pytest

from tessellate.entry import manager
from tests import _seed_r9_1109 as sd


@pytest.mark.parametrize("typed", ["what did I say about budget last week", "what did I write about the budget last week"])
def test_a_week_with_nothing_on_the_subject_says_so(client, session, monkeypatch, typed):
    sd.fix_clock(monkeypatch)
    old = manager.create_entry(session, "# Budget review\n\nThe budget is tight this quarter.")
    old.created_at = sd.NOW.replace(tzinfo=None) - timedelta(days=60)
    other = manager.create_entry(session, "# Garden\n\nPlanted the tomatoes.")
    other.created_at = sd.NOW.replace(tzinfo=None) - timedelta(days=6)
    session.commit()
    result = sd.ask(client, typed, notes_only=True)
    finals = [e["text"] for e in result["events"] if e.get("type") == "answer_final"]
    said = finals[-1] if finals else result["text"]
    assert "tomato" not in said.lower(), said


@pytest.mark.parametrize("typed", ["what did I say about budget last week", "what did I say about the budget last week", "what did I write about budget last week"])
def test_a_budget_nobody_wrote_about(client, session, monkeypatch, typed):
    sd.fix_clock(monkeypatch)
    other = manager.create_entry(session, "# Garden\n\nPlanted the tomatoes. I said I would water them.")
    other.created_at = sd.NOW.replace(tzinfo=None) - timedelta(days=6)
    session.commit()
    result = sd.ask(client, typed, notes_only=True)
    finals = [e["text"] for e in result["events"] if e.get("type") == "answer_final"]
    said = finals[-1] if finals else result["text"]
    assert "tomato" not in said.lower(), said
