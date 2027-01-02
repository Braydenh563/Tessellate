"""A note as close to two categories as to one is not filed by meaning alone (2026-12-26).

With the search model the installers carry and no chat model, filing put 11 of 38 new notes in a wrong
category where the notebook's words put 3: every score sat over the bar, and what told a note with a
home from one without was its lead over the next category. Now 2 wrong, with the same 22 right: a near
tie waits, and so does a word whose category the meaning puts well behind another.
"""

from __future__ import annotations

import os

import pytest

from tessellate.ai import janitor
from tests import _suggest_eval as measured
from tests.test_janitor_knn import DirectedEmbeddings, _note


def _filed(session, content: str, direction: float):
    _note(session, "standup meeting about the ferry project", "Work", [1.0, 0.0, 0.0, 0.0])
    _note(session, "gym session, squats and rowing", "Health", [0.0, 1.0, 0.0, 0.0])
    session.commit()
    return janitor._semantic_category(session, content, DirectedEmbeddings({content: [1.0, direction, 0.0, 0.0]}))


def test_a_near_tie_waits(session):
    assert _filed(session, "the parcel is with number twelve", 0.95) is None


def test_a_clear_lead_is_filed(session):
    name, _confidence, method = _filed(session, "the parcel is with number twelve", 0.4)
    assert (name, method) == ("Work", "semantic-match")


@pytest.mark.parametrize(("said", "filed"), [("Health", "Health"), ("Work", "Work"), ("Garden", None)])
def test_the_notebooks_words_settle_a_near_tie_between_its_two(session, monkeypatch, said, filed):
    from tessellate.ai import lexical_filing

    class Said:
        name, confidence = said, 70

    monkeypatch.setattr(lexical_filing, "lexical_category", lambda *_a, **_k: Said)
    found = _filed(session, "squats after standup", 0.95)
    assert (found and found[0]) == filed


def _by_words(session, monkeypatch, fake_ollama, *, kept: int) -> str:
    """Where a note lands when a word says Garden and its meaning is nearer Work, with `kept` notes in Garden."""
    from tessellate.ai import lexical_filing
    from tessellate.core import deps

    class Said:
        name, confidence = "Garden", 70

    for i in range(kept):
        _note(session, f"seed trays {i}", "Garden", [0.0, 1.0, 0.0, 0.0])
    _note(session, "standup", "Work", [1.0, 0.0, 0.0, 0.0])
    session.commit()
    fake_ollama.available = False
    monkeypatch.setattr(lexical_filing, "lexical_category", lambda *_a, **_k: Said)
    said = "two keys cut, one for the shed"
    embedder = DirectedEmbeddings({said: [0.4, 0.3, 0.87, 0.0]})
    return janitor.categorise(session, said, embedder, deps.get_model_manager(), fake_ollama)[0]


def test_a_word_in_its_other_sense_waits_when_the_meaning_disagrees(app_state, session, monkeypatch, fake_ollama):
    assert _by_words(session, monkeypatch, fake_ollama, kept=3) == janitor.UNCATEGORISED


def test_a_category_of_two_notes_is_not_judged_by_its_average(app_state, session, monkeypatch, fake_ollama):
    assert _by_words(session, monkeypatch, fake_ollama, kept=2) == "Garden"


@pytest.mark.evals
def test_the_bundled_search_model_files_new_notes_right_or_waits(app_state, session, fake_ollama):
    """`TESSELLATE_BUNDLED_MODELS=<folder> pytest -m evals`, with fastembed installed."""
    pytest.importorskip("fastembed")
    if not os.environ.get("TESSELLATE_BUNDLED_MODELS"):
        pytest.skip("TESSELLATE_BUNDLED_MODELS names no folder")
    from tessellate.core import deps
    from tessellate.core.database import Entry

    fake_ollama.available = False
    embeddings = deps.get_embeddings()
    for entry_id in measured.seed(session):
        assert embeddings.store_for_entry(session, session.get(Entry, entry_id))
    session.commit()
    right, wrong = [], []
    for probe in measured.PROBES:
        name, _confidence, method = janitor.categorise(session, probe["content"], embeddings, deps.get_model_manager(), fake_ollama)
        if method != "none":
            (right if name in probe["categories"] else wrong).append((probe["content"][:50], name, method))
    assert len(wrong) <= 2, wrong
    assert len(right) >= 22
