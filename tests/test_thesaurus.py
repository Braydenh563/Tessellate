"""L-general-682: an offline general thesaurus behind find by meaning, after the curated lists."""

from __future__ import annotations

from tessellate import data
from tessellate.ai import related_terms


def test_a_word_no_curated_list_holds_has_synonyms():
    car, lawyer = related_terms.related("car"), related_terms.close("lawyer")
    assert "automobile" in car
    assert "attorney" in lawyer


def test_a_word_is_never_its_own_synonym_and_the_licence_travels():
    sheet = data.table("thesaurus.json")
    assert "Princeton" in sheet["licence"]
    for word, same in sheet["words"].items():
        assert word not in same and len(same) <= 6


def test_curated_groups_still_rank_first():
    # "jogging" is the composer's group first; the general list only adds after it.
    assert "running" in related_terms.related("jogging")[:3]

