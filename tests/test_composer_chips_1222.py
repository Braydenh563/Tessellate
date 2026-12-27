"""The questions offered as chips, audit c1 (2026-12-22): a chip is a sentence a person would type."""

from __future__ import annotations

from datetime import date

import pytest

from tests import _seed_follow_1222 as base
from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import _chat


@pytest.mark.parametrize("asked", ["summarise my notes about Japan", "summarise all my notes on Japan", "summarise the notes for Japan"])
def test_the_chips_after_a_summary_name_the_subject(client, session, monkeypatch, asked):
    pin_clock(monkeypatch, base.NOW)
    base.seed(session)
    event = _chat(client, asked, [])
    said = str({k: v for k, v in event.items() if k != "text"})
    assert "What is the latest on" in said, said[:600]
    assert "latest on notes" not in said and "open in notes" not in said and "latest on all" not in said and "latest on the notes" not in said, said


def _note(i: int, content: str) -> dict:
    return {"id": i, "content": content, "created_at": "2026-12-21T09:00:00", "tags": [], "category": ""}


def test_a_note_named_for_its_place_makes_no_starter():
    """L-general-12852: "What is the latest on Inbox?" asks nothing; the next titled note is asked about."""
    from tessellate.ai import composer_voice

    notes = [_note(1, "# Inbox\n\nthings to sort"), {**_note(2, "# Japan trip\n\n3 to 17 April"), "created_at": "2026-12-20T09:00:00"}]
    asked = " ".join(c["query"] for c in composer_voice.suggested_searches(notes, today=date(2026, 12, 22)))
    assert "Inbox" not in asked and "Japan trip" in asked


@pytest.mark.parametrize("blank", ["# ", "#", "## \n", "#\n\n"])
def test_a_note_with_an_empty_title_makes_no_starter(blank):
    from tessellate.ai import composer_voice

    chips = composer_voice.suggested_searches([_note(1, blank), _note(2, "# Japan trip\n\n3 to 17 April")], today=date(2026, 12, 22))
    assert all("#" not in c["query"] for c in chips), chips
