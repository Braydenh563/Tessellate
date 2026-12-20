"""A count keeps its noun across a run of modifiers (L-chat-867)."""
from tessellate.ai import fact_check


def test_count_reaches_noun_past_three_words():
    assert fact_check._figures("You have 3 very old rarely opened notes") == [("3", "note")]


def test_wrong_count_with_modifiers_is_refused():
    counts = {"note": {"5"}}
    prose = "You have 3 very old rarely opened notes."
    assert not fact_check.keeps(prose, "You have 5 notes.", "how many notes", counts, False)
