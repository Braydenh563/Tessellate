"""L-general-595: a word-sense rule that adds a sense must not crash the words filer.

`in_context` appends the rule's bare word under its topic; `_pack_weights`
indexed `_keyword_index()[phrase]`, which lacks 14 of those pairs, so the
note was saved Uncategorised with no reason.
"""

from __future__ import annotations

import pytest

from tessellate.ai import lexical_filing, taxonomy

NOTES = [
    "Flight to Lisbon departs 9:40, terminal 2, seat 14C",
    "Night shift at the hospital this week",
    "Train station pickup at 5",
    "the terminal at the airport",
]


def _read(text):
    return taxonomy.in_context(text, taxonomy.topic_hits(text))


@pytest.mark.parametrize("text", NOTES)
def test_the_notes_that_crashed_get_a_weight(text):
    weights = taxonomy.topic_weights(text, _read(text))
    assert weights and all(w > 0 for w in weights.values())


def test_every_said_in_the_context_rules_survives_topic_weights():
    """The class, not the case: each rule's word, under its topic, in a sentence its cues argue for."""
    for said, _pattern, topic, _pro, _con in taxonomy._context_index():
        weights = taxonomy.topic_weights(said, {topic: [said]})
        assert weights.get(topic, 0) > 0, (said, topic)


def test_a_sense_a_rule_added_counts_for_the_rules_topic():
    text = "Flight to Lisbon departs 9:40, terminal 2, seat 14C"
    assert "Travel" in taxonomy.topic_weights(text, _read(text))


def test_a_fault_in_decide_still_gives_a_reason(session, monkeypatch):
    def boom(*_a, **_k):
        raise KeyError("terminal")

    monkeypatch.setattr(lexical_filing, "decide", boom)
    call = lexical_filing.filing_call(session, "Train station pickup at 5")
    assert call.category is None
    assert call.why and "waits" in call.why
