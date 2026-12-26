"""The bundled models' quality, on the real files (LEDGER 2900): the gate the weekly
check (`.github/workflows/model-pins.yml`) puts a newer version through before anyone
is asked to take it.

Runs only with `TESSELLATE_EVALS_BUNDLED` naming the new files (a folder
`packaging/fetch_bundled.py` filled) and `TESSELLATE_EVALS_BEFORE` the file
`python -m tests._bundled_evals` wrote with the files and the engine pinned now.
`TESSELLATE_EVALS_SPEECH` names the same 16 kHz mono WAV of someone talking. Never in the
ordinary suite, the same opt-in seam as the other real-embedder evals: a test there
loads no model.

Measured 2026-12-22 on the pinned files: 20 of 24 questions have their note first and 23
in the first three (the search adds keywords to this), and the model hears 1,414 of the
1,875 windows of the speech project's own test clip as speech.
"""

from __future__ import annotations

import os

import pytest

from tessellate.ai import vad
from tests import _bundled_evals
from tests._bundled_evals import NOTES, SAME_VECTOR, cos, heard, least_alike

NEW, BEFORE = os.environ.get("TESSELLATE_EVALS_BUNDLED"), os.environ.get("TESSELLATE_EVALS_BEFORE")
SPEECH = os.environ.get("TESSELLATE_EVALS_SPEECH")
pytestmark = [
    pytest.mark.evals,
    pytest.mark.skipif(not (NEW and BEFORE), reason="name TESSELLATE_EVALS_BUNDLED and TESSELLATE_EVALS_BEFORE to run"),
]


@pytest.fixture(scope="module")
def before():
    return _bundled_evals.read(BEFORE)


@pytest.fixture(scope="module")
def vectors(before):
    now = _bundled_evals.measured(NEW, None)
    print(f"before with {before['engine']}, new with {now['engine']}")
    return {"new": now["vectors"], "before": before["vectors"]}


def _found(vectors: dict[str, list[float]], within: int) -> int:
    """How many questions have their note in the first `within` places."""
    notes = [note for note, _ in NOTES]
    return sum(
        note in sorted(notes, key=lambda other: -cos(vectors[question], vectors[other]))[:within] for note, question in NOTES
    )


def test_a_question_in_other_words_finds_its_note(vectors):
    for within, least in ((1, 20), (3, 23)):
        new, before = _found(vectors["new"], within), _found(vectors["before"], within)
        print(f"in the first {within}: {new} of {len(NOTES)}, before {before}")
        assert new >= max(before, least)


def test_saved_notes_need_no_new_index(vectors):
    worst = least_alike(vectors["new"], vectors["before"])
    print(f"least alike: {worst:.4f}")
    assert worst >= SAME_VECTOR


# --- speech detection ---------------------------------------------------------------


@pytest.mark.skipif(not SPEECH, reason="name TESSELLATE_EVALS_SPEECH to run")
def test_speech_is_heard_where_it_was_heard_before(before):
    new = heard(NEW, _bundled_evals.samples_of(SPEECH))
    same = sum(a == b for a, b in zip(new, before["speech"], strict=True)) / len(new)
    print(f"speech: {sum(new)} of {len(new)} windows, {same:.1%} as before")
    assert any(new) and not all(new) and same >= 0.95


def test_silence_and_noise_are_not_speech():
    import numpy as np

    noise = np.random.default_rng(7).normal(0, 0.05, vad.RATE * 4).astype(np.float32)
    assert not any(heard(NEW, np.zeros(vad.RATE * 4, dtype=np.float32)))
    assert sum(heard(NEW, noise)) <= 2
