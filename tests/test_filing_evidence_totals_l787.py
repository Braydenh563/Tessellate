"""Runs the code: a word's total over every category is worked out once per note, not once per candidate (L-general-787)."""

from __future__ import annotations

from tessellate.ai import filing_evidence
from tests._clock import cpu_now

CATEGORIES = 300
WORDS = [f"word{i}" for i in range(40)]


class _Counting(dict):
    reads = 0

    def get(self, key, default=None):
        _Counting.reads += 1
        return super().get(key, default)


def _sums():
    return {f"cat{c}": _Counting({w: 1.0 for w in WORDS}) for c in range(CATEGORIES)}


def test_totals_are_read_once_per_word_across_all_candidates():
    sums, totals = _sums(), {}
    _Counting.reads = 0
    started = cpu_now()
    for c in range(CATEGORIES):
        filing_evidence.evidence(f"cat{c}", WORDS, {}, False, False, sums, totals)
    took = cpu_now() - started
    # One pass over every category per word, plus one own-bag read per word per candidate.
    assert _Counting.reads <= len(WORDS) * CATEGORIES + len(WORDS) * CATEGORIES, _Counting.reads
    assert took < 0.5, took


def test_the_answer_does_not_change():
    sums = {"a": {"x": 3.0, "y": 1.0}, "b": {"x": 1.0, "y": 1.0}}
    assert filing_evidence.evidence("a", ["x", "y"], {}, False, False, sums) == 1
    assert filing_evidence.evidence("a", ["x", "y"], {}, False, False, sums, {}) == 1
