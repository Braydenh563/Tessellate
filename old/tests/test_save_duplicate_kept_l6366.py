"""The save-time duplicate check prepares each saved note once (L-general-6366)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from tessellate.core.database import Entry
from tessellate.entry import duplicates

TEXTS = [
    "Pasta bake recipe with cheese and tomato",
    "Boiler pressure 0.7 at the gauge",
    "Milk and eggs and bread",
    "Read chapter 3 of the history book about Rome",
]


@pytest.fixture(autouse=True)
def _empty():
    duplicates._kept.clear()
    yield
    duplicates._kept.clear()


@pytest.fixture
def counted(monkeypatch):
    seen: list[str] = []
    real = duplicates._prepare
    monkeypatch.setattr(duplicates, "_prepare", lambda text: seen.append(text) or real(text))
    return seen


def _add(session, *texts: str) -> list[Entry]:
    rows = [Entry(content=text) for text in texts]
    session.add_all(rows)
    session.commit()
    return rows


def test_a_second_save_prepares_only_the_new_note(session, counted):
    _add(session, *TEXTS)
    (first,) = _add(session, "Guitar practice on the chords")
    assert duplicates.closest(session, first) is None
    assert len(counted) == len(TEXTS) + 1
    counted.clear()
    (second,) = _add(session, "eggs, bread and milk and")
    other, score = duplicates.closest(session, second)
    assert (other.content, score) == ("Milk and eggs and bread", 1.0)
    assert counted == [second.content]


def test_an_edited_note_is_read_as_it_now_stands(session):
    rows = _add(session, *TEXTS)
    (mine,) = _add(session, "Pasta bake recipe with cheese and tomato")
    assert duplicates.closest(session, mine)[0].id == rows[0].id
    rows[0].content = "Something else about the garden fence"
    session.commit()
    assert duplicates.closest(session, mine) is None


@pytest.mark.parametrize("left", TEXTS)
@pytest.mark.parametrize("right", [*TEXTS, "Boiler pressure 0.8 at the gauge", "the recipe with tomato and cheese"])
def test_the_kept_form_scores_as_the_words_do(left, right):
    kept = duplicates._score(duplicates._prepare_saved(left), duplicates._prepare_saved(right))
    assert kept == duplicates.similarity(left, right)


def test_nothing_readable_is_kept_and_it_stays_small(session):
    note = SimpleNamespace(content="x" * (duplicates.KEPT_TEXT_CHARS + 1))
    duplicates._prepare_saved(note.content)
    assert not duplicates._kept
    for n in range(2 * duplicates.SAVE_SCAN + 50):
        duplicates._prepare_saved(f"note number {n} about a shed")
    assert len(duplicates._kept) == 2 * duplicates.SAVE_SCAN
    for key, (norm, words) in duplicates._kept.items():
        assert all(type(x) is int for x in (key, norm, *words))
