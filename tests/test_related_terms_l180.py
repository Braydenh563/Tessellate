"""L-general-180: find by meaning with no model.

The owner: "Ill try to search for smth similar or related" and "isnt there
whole libraries and word lists ... use those ... to their upmost". With the
embedding model off the cosine is zero, so a word the note never says found
nothing (the anything eval: 0 of 8 meaning queries). `ai/related_terms.py`
builds a related-words table from the lists the app already ships, and the
search engine ORs each word with its related words in a pass of its own,
ranked under what the words as typed found."""

from __future__ import annotations

import pytest

from tessellate.ai import related_terms
from tests._clock import SUITE_NOW, pin_clock


@pytest.mark.parametrize(
    ("word", "near"),
    [
        ("jogging", "running"),  # composer synonym group, through its ending
        ("asia", "japan"),  # the clock's place table: a region holds its countries
        ("purchase", "store"),  # synonym group, one step on through "shopping"
        ("bedtime", "sleep"),  # filing taxonomy: a term names its topic
        ("expenses", "budget"),  # taxonomy and the composer's concepts
        ("money", "rent"),  # composer concept members
    ],
)
def test_a_word_names_its_related_words(word, near):
    assert near in related_terms.related(word)


def test_a_word_is_never_its_own_related_word():
    for word in ("jogging", "receipt", "travel", "asia"):
        found = related_terms.related(word)
        assert word not in found
        assert not set(related_terms.forms(word)) & set(found)


def test_rest_is_not_reset():
    """A related word is a meaning, never a spelling neighbour."""
    assert "reset" not in related_terms.related("rest")


def test_a_short_or_odd_word_has_none():
    assert related_terms.related("go") == ()
    assert related_terms.related("x-ray") == ()


def test_the_list_is_capped():
    assert all(len(related_terms.related(w)) <= related_terms.MAX_RELATED for w in ("asia", "expenses", "money"))


def _note(session, content):
    from tessellate.entry import manager

    entry = manager.create_entry(session, content, tags=[])
    session.commit()
    return entry


@pytest.fixture()
def notebook(session, monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)
    return {
        "running": _note(session, "Running log: five km along the river, legs tired"),
        "japan": _note(session, "Japan trip: Tokyo first, then the temples"),
        "sleep": _note(session, "Sleep habits: lights out by ten, no phone"),
        "bread": _note(session, "Banana bread with walnuts"),
    }


def _ids(session, q):
    from tessellate.search import engine

    return [(hit.ref_id, hit) for hit in engine.search(session, q, ctx=None)]


@pytest.mark.parametrize(
    ("query", "want"), [("jogging", "running"), ("asia travel", "japan"), ("bedtime", "sleep")]
)
def test_a_meaning_query_finds_the_note_with_no_model(session, notebook, query, want):
    found = _ids(session, query)
    assert found and found[0][0] == notebook[want].id
    assert any("related word" in why for why in found[0][1].explain)


def test_a_related_hit_ranks_under_a_typed_word_hit(session, notebook):
    """Running is typed in one note and only related to the other."""
    typed = _note(session, "Jogging shoes need replacing")
    found = [ref for ref, _ in _ids(session, "jogging")]
    assert found[0] == typed.id


def test_a_query_that_answers_itself_gains_no_related_noise(session, notebook):
    for n in range(3):
        _note(session, f"Banana bread variation {n}")
    found = {ref for ref, _ in _ids(session, "banana bread")}
    assert notebook["running"].id not in found and notebook["japan"].id not in found



def test_a_related_hit_cannot_outscore_a_typed_one(session, notebook):
    """One mention in a long note scored under a short note full of the related word,
    so the Find anything list (sorted by score) led with "matched a related word"."""
    typed = _note(session, "Gear list for the autumn: " + "boots, tent, stove, map, " * 40 + "jogging shoes")
    _note(session, "Running running running")
    hits = [hit for _ref, hit in _ids(session, "jogging")]
    assert hits[0].ref_id == typed.id, [(h.ref_id, h.score, h.explain) for h in hits]
    related = [h.score for h in hits if any("related word" in why for why in h.explain)]
    assert related and max(related) < hits[0].score
