"""L-chat-1900 (R9 seed, no model)."""

from __future__ import annotations

import pytest

import tests._seed_r9_1109 as sd


@pytest.fixture
def say(client, session, monkeypatch):
    sd.seed(session)
    go = sd.asker(client, monkeypatch)
    return lambda q: go(q)[0]


def test_is_x_due_by_a_date_is_judged_as_a_deadline_claim(say):
    text = say("is the Q4 report due by 20 November?")
    assert text.startswith("Yes"), text
    assert "20 November" in text


def test_a_wrong_deadline_is_no(say):
    assert say("is the Q4 report due by 15 November?").startswith("No"), "wrong date"


def test_is_x_due_without_a_date_stays_with_the_due_reader(say):
    assert not say("is the Q4 report due?").startswith(("Yes. “", "No. “"))
