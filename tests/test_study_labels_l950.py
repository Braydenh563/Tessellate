"""L-chat-950: a card needs a term and a description, never a label and its value (fixed text, no model)."""

from __future__ import annotations

import pytest

from tessellate.ai import study


def _cards(text):
    return study.cards(f"# ACC2100\n\n{text}\n")


@pytest.mark.parametrize("text", [
    "The lecturer is Dr Helen Marsh.",
    "Lecturer is Dr Helen Marsh.",
    "Formula sheet is allowed, one page double sided.",
    "- Room: B12 in the east wing",
    "Revenue is money.",
    "Due is Friday noon.",
])
def test_a_label_and_its_value_makes_no_card(text):
    made = [(c.kind, c.q, c.a) for c in _cards(text) if c.kind in ("define", "term")]
    assert not made, made


def test_a_real_definition_still_makes_a_define_and_a_term_card():
    kinds = {c.kind: c for c in _cards("Accruals are revenue earned or costs incurred but not yet paid or received.")}
    assert "define" in kinds and "term" in kinds
    assert "accrual" not in kinds["term"].q.lower()


def test_a_term_longer_than_four_words_makes_no_term_card():
    kinds = [c.kind for c in _cards("The very long running process scheduler is the part of the system that picks the next job.")]
    assert "term" not in kinds
