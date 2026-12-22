"""A clock time cut out of a reminder takes its own "at" or "by" with it (the owner's
screenshot, 2026-12-22: "go and play golf at at Boomerang Hills" from "... golf at 1am at
Boomerang Hills")."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai.reminder_parser import read_by_rule

NOW = datetime(2026, 12, 22, 12, 0)


@pytest.mark.parametrize(
    ("said", "words"),
    [
        ("I'm going to go and play golf at 1am at Boomerang Hills", "I'm going to go and play golf at Boomerang Hills"),
        ("play golf at 1am at Boomerang Hills tomorrow", "Play golf at Boomerang Hills"),
        ("send the form by 5pm to Sam", "Send the form to Sam"),
        ("eat at noon with Alex", "Eat with Alex"),
        ("meet Sam on Friday on the pier", "Meet Sam on the pier"),
    ],
)
def test_the_time_leaves_no_preposition_behind(said, words):
    assert read_by_rule(said, NOW)["text"] == words
