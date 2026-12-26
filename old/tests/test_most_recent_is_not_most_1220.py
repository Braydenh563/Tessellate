"""The records reader read "most" of "twelve most recent notes" as the high end of a measure: the answer was
"The twelve notes with the most words", ordered by length, under the person's "show me my twelve most recent
notes" (real-model eval `test_records_tool_evals`, 2026-12-20). "Most recent" is the date order, newest first."""

from __future__ import annotations

import datetime as dt

import pytest

from tessellate.ai import composer_records, composer_sources

TODAY = dt.date(2026, 12, 12)


@pytest.mark.parametrize("question", [
    "Show me my twelve most recent notes.",
    "show me my 12 most recent notes",
    "my twelve most recent notes",
    "What have I been writing lately? Show me my twelve most recent notes.",
])
def test_most_recent_with_a_count_is_the_newest_notes_not_the_longest(question):
    query = composer_records.parse(question, TODAY, composer_sources.SOURCES)
    assert query is not None and query.limit == 12
    assert (query.sort, query.direction) == ("", ""), (query.sort, query.direction)
    assert query.order == "newest"
