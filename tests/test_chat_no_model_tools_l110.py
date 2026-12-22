"""L110: with no model, Chat answers "what contradicts" and "what is in the bin" itself; a model turn
sends the composer's own next-question chips with its preview (`test_composer_chips_1110.py`)."""

import datetime as dt

import pytest

from tessellate.entry import manager
from tests import _seed_1031c as seed_c


@pytest.fixture
def chat(client, session, monkeypatch):
    seed_c.seed(session, filler=10)
    return seed_c.asker(client, monkeypatch, chat=True)


def test_contradictions_are_listed_without_a_model(chat, session):
    for text, day in (("My address is 12 Oak Street.", 3), ("My address is now 4 Birch Road.", 20)):
        manager.create_entry(session, text, "Personal").created_at = dt.datetime(2026, 8, day, 9)
    session.commit()
    said, _ = chat("do any of my notes contradict each other")
    assert said.startswith("Each change of mind in your dated notes") and "4 Birch Road" in said and "12 Oak Street" in said


def test_a_plan_left_open_is_not_a_contradiction(chat):
    """The seed's plan to see Kyoto and Nara was listed as a change of mind (audit 1222 b1)."""
    said, _ = chat("do any of my notes contradict each other")
    assert "no change of mind" in said and "Kyoto" not in said


@pytest.mark.parametrize("question", ["what is in my bin", "show me the deleted notes"])
def test_the_bin_is_listed_without_a_model(chat, question):
    assert chat(question)[0] == "The bin is empty."
