"""The offline reference (L-chat-3671): the shelf file, the look-ups and what they do with a damaged file."""

from __future__ import annotations

import pytest

from tessellate.ai import composer_reference as reference
from tessellate.core import shelf


def test_a_shelf_gives_back_every_row_and_nothing_else(tmp_path):
    path = tmp_path / "a.shelf"
    shelf.write(path, [(f"key {n}", {"n": n}) for n in range(500)], {"source": "a test"})
    held = shelf.Shelf(path)
    assert held.get("key 0") == {"n": 0} and held.get("key 499") == {"n": 499}
    assert held.get("key 500") is None and "key 7" in held
    assert held.about["source"] == "a test"


@pytest.mark.parametrize("damage", [b"", b"not a shelf at all", None])
def test_a_missing_or_damaged_shelf_is_an_empty_one(tmp_path, damage):
    path = tmp_path / "b.shelf"
    if damage is not None:
        path.write_bytes(damage)
    assert shelf.Shelf(path).get("anything") is None


@pytest.mark.parametrize("name", ["photosynthesis", "gravity", "Shakespeare", "the french revolution", "Democracy", "blockchain", "DNA"])
def test_everyday_subjects_have_an_article_with_its_credit(name):
    found = reference.article(name)
    assert found and len(found.text) > 60
    assert "Wikipedia" in found.credit


def test_an_unknown_subject_is_none_not_the_nearest_thing():
    assert reference.article("zorblatt quimfer") is None
    assert reference.country("Narnia") is None


@pytest.mark.parametrize(("name", "capital"), [("Australia", "Canberra"), ("japan", "Tokyo"), ("Qatar", "Doha"), ("Brazil", "Brasília")])
def test_a_country_names_its_capital(name, capital):
    assert capital in reference.country(name)[1]["capital"]


def test_a_word_has_senses_with_a_part_of_speech():
    key, senses = reference.senses("ephemeral")
    assert key == "ephemeral" and senses[0][0] and senses[0][1]
    assert reference.is_word("photosynthesis") and not reference.is_word("explian")


def test_the_shipped_reference_stays_under_five_megabytes():
    from pathlib import Path

    folder = Path(shelf.__file__).resolve().parents[1] / "data"
    size = sum((folder / name).stat().st_size for name in ("dictionary.shelf", "reference.shelf", "countries.json"))
    assert size < 5_000_000
