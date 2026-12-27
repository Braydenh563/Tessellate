"""The records reader read "most" of "twelve most recent notes" as the high end of a measure: the answer was
"The twelve notes with the most words", ordered by length, under the person's "show me my twelve most recent
notes" (real-model eval `test_records_tool_evals`, 2026-12-20). "Most recent" is the date order, newest first."""

from __future__ import annotations

import pytest

from tests import _seed_composer_1212 as base
from tests._rows_1227 import answered


@pytest.mark.parametrize("question", [
    "Show me my twelve most recent notes.",
    "show me my 12 most recent notes",
    "my twelve most recent notes",
    "What have I been writing lately? Show me my twelve most recent notes.",
])
def test_most_recent_with_a_count_is_the_newest_notes_not_the_longest(session, question):
    base.seed(session)
    said = answered(session, question, base.NOW)
    assert "newest" in said.split("\n")[0] and "longest" not in said, said
    assert said.count("\n- ") == 12 and said == answered(session, "my last 12 notes", base.NOW), said
