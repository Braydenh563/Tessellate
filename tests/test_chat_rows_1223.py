"""Hub 13 chat rows of 2026-12-23: each test names its ledger row."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from tessellate.ai import commands

NOW = datetime(2026, 12, 22, 10, 0, tzinfo=timezone.utc)


@pytest.mark.parametrize("said", ["Phone question", "phone charger", "Phone bill", "call recording"])
def test_two_words_naming_a_topic_are_no_reminder(said):
    """L-chat-3241."""
    found = commands.read(said, NOW)
    assert not found or found["intent"] != "reminder", found


@pytest.mark.parametrize("said", ["call anna", "call mum", "phone landlord", "Call Anna", "ring jack"])
def test_a_person_to_phone_still_is_one(said):
    found = commands.read(said, NOW)
    assert found and found["intent"] == "reminder", found
