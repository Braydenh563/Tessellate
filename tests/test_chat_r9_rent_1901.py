"""L-chat-1901 (R9 seed, no model): a due month is not a start date."""

from __future__ import annotations

import pytest

import tests._seed_r9_1109 as sd


@pytest.fixture
def say(client, session, monkeypatch):
    sd.seed(session)
    go = sd.asker(client, monkeypatch)
    return lambda q: go(q)[0]


def test_a_due_month_is_not_a_start_date(say):
    text = say("how has my rent changed over time")
    assert "since January" not in text, text
    assert "due in January" in text, text
