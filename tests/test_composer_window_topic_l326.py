"""L-chat-326: a topic inside a window reads tags and category as well as the body, and the window grammar leaves no leftover word as a topic.

Fixed clock: Sunday 6 December 2026, 10:00. "last week" is 23 to 29 November.
"""

from __future__ import annotations

import re
from datetime import datetime

import pytest

from tessellate.core import clock
from tessellate.entry import manager
from tests._clock import pin_clock
from tests.test_composer_route_688 import _ask

NOW = datetime(2026, 12, 6, 10, 0)
TODAY = NOW.date()


@pytest.fixture(autouse=True)
def _fixed_now(monkeypatch):
    pin_clock(monkeypatch, NOW)
    monkeypatch.setattr(clock, "today", lambda: TODAY)


def _note(session, content: str, made: str, tags=None):
    entry = manager.create_entry(session, content, tags=tags)
    entry.created_at = datetime.fromisoformat(made)
    entry.updated_at = entry.created_at
    session.commit()
    manager.record_dates(session, entry, now=entry.created_at)
    session.commit()
    return entry


@pytest.fixture
def notebook(session):
    _note(session, "Tutorial\n\nWorked through week 12 problems.", "2026-11-24T10:00", tags=["uni"])
    _note(session, "Dear diary\n\nA quiet day, long walk.", "2026-11-25T21:00", tags=["diary"])
    _note(session, "Groceries\n\nMilk and rice.", "2026-11-26T09:00")


@pytest.mark.parametrize("question", [
    "what did I write about uni last week",
    "what did I write about uni during last week",
    "notes about uni from last week",
])
def test_a_topic_in_a_window_reads_the_tags(client, notebook, question):
    said = _ask(client, question, history=[])["text"]
    assert "Tutorial" in said and "did not write anything" not in said, (question, said)


@pytest.mark.parametrize("question", ["diary entries from last week", "what are my diary entries from last week"])
def test_a_tag_noun_in_a_window_finds_the_tagged_notes(client, notebook, question):
    said = _ask(client, question, history=[])["text"]
    assert "Dear diary" in said and "Groceries" not in said, (question, said)


@pytest.mark.parametrize("question", [
    "what did I write about uni over the weekend of 21 november",
    "what did I write about gym in the end of november",
])
def test_no_window_word_is_quoted_as_the_topic(client, notebook, question):
    said = _ask(client, question, history=[])["text"].lower()
    assert not re.search(r"about (?:of|during|over|in|the end|end of)\b", said), (question, said)
