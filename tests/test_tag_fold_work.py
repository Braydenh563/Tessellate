"""A tag is folded once however many notes carry it, and the answers are the ones the per-note reading gave
(L-general-6366: `suggest` runs on every save and while a draft is typed)."""

from __future__ import annotations

import random
from types import SimpleNamespace

from tessellate.ai import tagging

TAGS = ["japan", "Japan", "japans", "running", "app idea", "app-idea", "work/client", "exam", "lecture", "gym", "legs", "5x5", "the", "Ideas"]


def _docs(seed: int, notes: int) -> list:
    rng = random.Random(seed)
    return [(i, SimpleNamespace(tags=rng.sample(TAGS, rng.choice([0, 1, 2, 3, 4])))) for i in range(notes)]


def _by_note(docs: list) -> tuple[dict, dict, dict]:
    """The vocabulary read one note's tag at a time, as it was before."""
    spellings: dict = {}
    together: dict = {}
    for _id, doc in docs:
        keys = {tagging._key(tag) for tag in doc.tags}
        for tag in doc.tags:
            spelled = spellings.setdefault(tagging._key(tag), {})
            spelled[tag] = spelled.get(tag, 0) + 1
        for key in keys:
            pairs = together.setdefault(key, {})
            for other in keys - {key}:
                pairs[other] = pairs.get(other, 0) + 1
    spelled = {key: max(names, key=lambda tag: (names[tag], tag.islower())) for key, names in spellings.items()}
    return spelled, {key: sum(names.values()) for key, names in spellings.items()}, together


def test_the_vocabulary_is_the_one_read_note_by_note():
    for seed in range(6):
        docs = _docs(seed, 5 + seed * 20)
        vocab = tagging._vocabulary(docs)
        assert (vocab.spelled, vocab.uses, vocab.together) == _by_note(docs)
        assert list(vocab.spelled) == list(_by_note(docs)[0])


def test_each_tag_is_folded_once_however_many_notes_carry_it(monkeypatch):
    folded: list[str] = []
    real = tagging.tag_words
    monkeypatch.setattr(tagging, "tag_words", lambda tag: (folded.append(tag), real(tag))[1])
    docs = _docs(1, 600)
    tagging._vocabulary(docs)
    tagging._slips_as_tags("Japn trip, jogging and the 5x5", docs, related=True)
    distinct = len(tagging._carried(docs))
    #: Once each for the vocabulary's keys and once for the slip reading's words.
    assert len(folded) == 2 * distinct, f"{len(folded)} folds for {distinct} tags"
