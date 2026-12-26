"""L-chat-413 (owner 2026-12-07, library utilisation): every pick of a near name among the person's own (a
category in chat, a category being made, a filter value in search, the saved name in a greeting) goes through
`close_names`, scored by the bundled `rapidfuzz`, so the same words in another order find the name (a
SequenceMatcher ratio put "notes meeting" at 54%, under the 60% line, so `_nearest` finding it shows the helper)."""

from __future__ import annotations

import pytest

from tessellate.ai import close_names, greeting_names, notebook_filters
from tessellate.search import query

NAMES = ["Meeting notes", "Work", "Reading list", "Garden"]


@pytest.mark.parametrize(
    ("typed", "found"),
    [("meeting notes", "Meeting notes"), ("meetng notes", "Meeting notes"), ("notes meeting", "Meeting notes"), ("list reading", "Reading list"), ("gardn", "Garden"), ("WORK", "Work"), ("eading list", "Reading list"), ("meetin gnotes", "Meeting notes")],
)
def test_the_closest_name_reads_slips_case_and_word_order(typed, found):
    assert close_names.closest(typed, NAMES) == found


@pytest.mark.parametrize("typed", ["zebra", "holiday", ""])
def test_a_word_near_nothing_finds_nothing(typed):
    assert close_names.closest(typed, NAMES) == ""
    assert close_names.closest("work", []) == ""


def test_the_cutoff_is_a_fraction_and_alike_is_case_blind():
    assert close_names.alike("Priya", "priya") == 1.0
    assert 0.72 <= close_names.alike("Pryia", "Priya") < 1.0
    assert close_names.closest("gardn", NAMES, cutoff=0.95) == ""


def test_the_call_sites_ask_close_names():
    assert notebook_filters._nearest("notes meeting", NAMES) == "Meeting notes"  # noqa: SLF001
    assert greeting_names._name_mentions("Morning Pryia, ready?", "Priya") == ["Pryia"]  # noqa: SLF001
    assert query.operator_notices("", {"is": ["pinnd"]})[0].startswith("No filter called is:pinnd. Did you mean is:pinned?")
