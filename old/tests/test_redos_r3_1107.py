"""Composer round 3 (2026-11-07): the readers the round added are linear on
50,000-character runs (CodeQL polynomial ReDoS; same shape as test_redos_1107.py)."""

from __future__ import annotations


#: The readers are pure compute on this thread, so the bound reads this thread's CPU (`cpu_now`): the
#: process clock also counted other threads an earlier test left in the xdist worker, and failed a
#: docs-only PR at 3.05s for a call that takes 0.13s cold (PR 380, 2026-12-14). The bound is unchanged.
from tests._clock import cpu_now
import pytest

from tessellate.ai import composer_ask, composer_body, composer_property, question_noise
from tessellate.ai import composer_digest_lines
from tessellate.ai import composer_digest_tense

N = 50_000
BOUND_S = 2.0

RUNS = {
    "letters": "a" * N,
    "spaces": " " * N,
    "possessives": "x's " * (N // 4),
    "number of": "number of " * (N // 10),
    "number for": "number for the " * (N // 14),
    "apostrophes": "'" * N,
    "number then spaces": "what is the number" + " " * N + "!",
    "sentence breaks": ". A" * (N // 3),
    "labelled": "Wedding table: " + "A b " * (N // 4),
    "colons": ":" * N,
    "when words": "when is " * (N // 8),
    "first notes": "first note " * (N // 11),
    "she he": "she he " * (N // 7),
}

READERS = {
    "composer_property.asked": composer_property.asked,
    "composer_property.subject": composer_property.subject,
    "question_noise.slips_only": question_noise.slips_only,
}


@pytest.mark.parametrize("run", RUNS)
@pytest.mark.parametrize("reader", READERS)
def test_each_reader_is_linear(reader, run):
    started = cpu_now()
    READERS[reader](RUNS[run])
    assert cpu_now() - started < BOUND_S, (reader, run)


REGEXES = {
    "digest._SENTENCE_BREAK": composer_digest_lines._SENTENCE_BREAK,
    "digest._LABELLED": composer_digest_tense._LABELLED,
    "digest._OWN_DATE": composer_digest_lines._OWN_DATE,
    "digest._WHEN_NOW": composer_digest_lines._WHEN_NOW,
    "body._OWN_DATE": composer_body._OWN_DATE,
    "digest._PRONOUN_START": composer_digest_lines._PRONOUN_START,
    "digest._PERSON_TITLE": composer_digest_lines._PERSON_TITLE,
    "digest._FIRST_PERSON": composer_digest_lines._FIRST_PERSON,
    "body._DAYISH": composer_body._DAYISH,
    "ask._ORDINAL_NOTE": composer_ask._ORDINAL_NOTE,
    "ask._DATE_ASK": composer_ask._DATE_ASK,
}


@pytest.mark.parametrize("run", RUNS)
@pytest.mark.parametrize("name", REGEXES)
def test_each_new_pattern_is_linear(name, run):
    started = cpu_now()
    REGEXES[name].search(RUNS[run])
    REGEXES[name].match(RUNS[run])
    assert cpu_now() - started < BOUND_S, (name, run)
