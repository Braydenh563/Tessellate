"""The owner, 2026-12-13, in the Statistics box: 'how many notes did I write
with "test"?' said "You have 43 notes.", the total, with the word dropped. A
word after "did I write with", or in quotes, is the word to count."""

from __future__ import annotations

import re
from datetime import datetime, timezone

import pytest

NOTES = ("# Test run\n\nA test of the new pump.", "# Shopping\n\nEggs and milk.", "# Exam\n\nThe test is on Friday.")
NOW = datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)


@pytest.mark.parametrize("question", ['how many notes did I write with "test"?', "how many notes did I write with test?",
                                      'how many notes have "test"?', 'How many notes mention "test"', "how many notes did I make containing test"])
def test_a_word_after_the_count_is_counted_not_the_total(question, client, session):
    from tessellate.ai import notebook_stats, stats_ask
    from tessellate.entry import manager

    for content in NOTES:
        manager.create_entry(session, content)
    session.commit()
    got = notebook_stats.answer(question, session)
    assert got is not None and got.kind == "mention-count", (question, got)
    assert "2 notes mention test" in got.text, (question, got.text)
    #: The ask box reads the notebook's own tables (L-chat-3660) where it can: the same count, the word in quotes.
    got = stats_ask.ask(question, session, NOW, {})
    assert got.value == 2 and re.search("2 notes (?:that )?mention “?test”?[.]", got.text), (question, got)


@pytest.mark.parametrize("question", ["how many notes did I write?", "how many notes do I have", "how many notes did I write this week"])
def test_a_plain_count_is_still_not_a_word_count(question, client, session):
    from tessellate.ai import notebook_stats
    from tessellate.entry import manager

    for content in NOTES:
        manager.create_entry(session, content)
    session.commit()
    got = notebook_stats.answer(question, session)
    assert got is None or got.kind != "mention-count", (question, got)
