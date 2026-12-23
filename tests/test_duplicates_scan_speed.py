"""The duplicate scan returns what the all-pairs loop returned, without
comparing every pair (measured 196 ms at 60 notes before, 8 to 15 ms after; the
500-note cap took over 25 s, and 2,000 notes now scan in about 0.7 s).
"""

from __future__ import annotations

import random

import pytest

from tessellate.entry import duplicates
from tests._clock import least_cpu


def _brute(texts: list[str], threshold: float) -> dict[tuple[int, int], float]:
    """The old all-pairs loop. Notes with identical text are joined to the
    first of them only (a star, not every pair): the same groups and the same
    best score, without k(k-1)/2 pairs for k copies."""
    first_of: dict[str, int] = {}
    out = {}
    for i, text in enumerate(texts):
        first_of.setdefault(duplicates.normalise(text), i)
    for i in range(len(texts)):
        for j in range(i + 1, len(texts)):
            norm = duplicates.normalise(texts[j])
            if duplicates.normalise(texts[i]) == norm and first_of[norm] != i:
                continue
            score = duplicates.similarity(texts[i], texts[j])
            if score >= threshold:
                out[(i, j)] = score
    return out


def _fast(texts: list[str], threshold: float) -> dict[tuple[int, int], float]:
    prepared = [duplicates._prepare(t) for t in texts]
    return {(i, j): s for i, j, s in duplicates._similar_pairs(prepared, threshold)}


@pytest.mark.parametrize("threshold", [0.4, 0.72, 0.9, 1.0])
def test_the_pruned_scan_finds_exactly_the_pairs_the_full_loop_finds(threshold):
    rng = random.Random(11)
    vocab = [f"w{n}" for n in range(60)] + ["a", "I", "the", "and"]
    texts = []
    for _ in range(160):
        if texts and rng.random() < 0.35:
            words = rng.choice(texts).split()
            for _ in range(rng.randint(0, 3)):
                if words:
                    words[rng.randrange(len(words))] = rng.choice(vocab)
            rng.shuffle(words)
        else:
            words = [rng.choice(vocab) for _ in range(rng.randint(0, 14))]
        texts.append(" ".join(words) + rng.choice(["", ".", "!"]))
    texts += ["", "", "a", "A!", "I", "..."]  # no words at all, or only one-letter ones
    assert _fast(texts, threshold) == pytest.approx(_brute(texts, threshold))


def test_two_thousand_notes_scan_in_about_a_second():
    rng = random.Random(5)
    vocab = [f"word{n}" for n in range(3000)] + "the a of and to in for with".split()
    texts = []
    for _ in range(2000):
        if texts and rng.random() < 0.1:
            words = rng.choice(texts).split()
            words[rng.randrange(len(words))] = "edited"
        else:
            words = [rng.choice(vocab) for _ in range(rng.randint(30, 90))]
        texts.append(" ".join(words) + ".")
    prepared = [duplicates._prepare(t) for t in texts]
    # Best of three: one pass on a loaded CI runner read 2.51 s against 0.57 s
    # locally; the fastest pass is the code's cost, the rest is the neighbours.
    cpu, found = least_cpu(lambda: list(duplicates._similar_pairs(prepared, duplicates.DEFAULT_THRESHOLD)), under=2.0)
    assert found  # the near-copies were seeded in
    assert cpu.took < 2.0, f"{cpu.took:.2f}s; {cpu.why}"


def _dense(texts: list[str], threshold: float) -> dict[tuple[int, int], float]:
    prepared = [duplicates._prepare(t) for t in texts]
    return {(i, j): s for i, j, s in duplicates._similar_pairs_dense(prepared, threshold)}


@pytest.mark.parametrize("threshold", [0.4, 0.72, 0.9, 1.0])
def test_the_dense_scan_finds_exactly_the_pairs_the_full_loop_finds(threshold):
    """ARCH-11 (audit 2026-10-05): the matrix product is the same answer."""
    rng = random.Random(23)
    vocab = [f"w{n}" for n in range(40)] + ["a", "I", "the", "and"]
    texts = []
    for _ in range(200):
        if texts and rng.random() < 0.35:
            words = rng.choice(texts).split()
            rng.shuffle(words)
        else:
            words = [rng.choice(vocab) for _ in range(rng.randint(0, 14))]
        texts.append(" ".join(words) + rng.choice(["", ".", "!"]))
    texts += ["", "", "a", "A!", "I", "...", "same words", "same words", "words same"]
    assert _dense(texts, threshold) == pytest.approx(_brute(texts, threshold))


def test_a_small_vocabulary_takes_the_dense_scan_and_stays_quick():
    """The audit's notebook: thousands of notes over a few hundred words, where
    no word is rare and the prefix filter compares nearly every pair in
    Python (86 s at 5,000 notes on a live server). 1,500 such notes took
    14.5 s through the prefix filter on the box that measured it."""
    rng = random.Random(3)
    vocab = [f"w{n}" for n in range(300)]
    texts = [" ".join(rng.choice(vocab) for _ in range(140)) for _ in range(1500)]
    texts.append(texts[7] + " extra")
    prepared = [duplicates._prepare(t) for t in texts]
    cpu, found = least_cpu(lambda: list(duplicates._scan(prepared, duplicates.DEFAULT_THRESHOLD)), under=4.0)
    assert (7, 1500) in {(i, j) for i, j, _s in found}
    assert cpu.took < 4.0, f"{cpu.took:.2f}s; {cpu.why}"


def test_a_long_tail_vocabulary_keeps_the_prefix_filter():
    rng = random.Random(5)
    vocab = [f"word{n}" for n in range(3000)]
    prepared = [duplicates._prepare(" ".join(rng.choice(vocab) for _ in range(40))) for _ in range(500)]
    work, words = duplicates._prefix_work(prepared, duplicates.DEFAULT_THRESHOLD)
    assert len(prepared) ** 2 * words / 2 >= work * duplicates.DENSE_PER_CANDIDATE


#: L-world-class-410 (2026-11-21): a note's own word, one no other note holds
#: ("Note 4123"), can never be shared, yet it counted in the dense scan's
#: vocabulary. Each note's number put 5,000 notes over 25 common words past
#: the dense budget, so the prefix filter compared nearly every pair in
#: Python: `GET /tidy` (the dashboard's Tidy badge) took 70 s and the
#: server's memory climbed to 2.1 GB. The matrix is built over shared words.
def _numbered(count: int, seed: int) -> list[str]:
    rng = random.Random(seed)
    vocab = "harbor launch plan garden bread river budget meeting travel recipe draft notes ideas".split()
    return [f"note{n} " + " ".join(rng.choice(vocab) for _ in range(rng.randint(3, 30))) for n in range(count)]


@pytest.mark.parametrize("threshold", [0.4, 0.72, 0.9, 1.0])
def test_words_held_by_one_note_change_no_dense_answer(threshold):
    texts = _numbered(160, 11) + ["solo", "solo", "", "alone words here"]
    assert _dense(texts, threshold) == pytest.approx(_brute(texts, threshold))


def test_a_word_of_its_own_on_every_note_keeps_the_dense_scan(monkeypatch):
    prepared = [duplicates._prepare(t) for t in _numbered(1500, 13)]
    work, words = duplicates._prefix_work(prepared, duplicates.DEFAULT_THRESHOLD)
    #: Only the 13 shared words make columns; the 1,500 numbers do not.
    assert words == 13
    #: The dense scan and no other: at this size the prefix filter is inside the time budget too, so time cannot tell.
    monkeypatch.setattr(duplicates, "_similar_pairs", lambda *_: pytest.fail("the prefix filter ran"))
    cpu, found = least_cpu(lambda: list(duplicates._scan(prepared, duplicates.DEFAULT_THRESHOLD)), under=4.0)
    assert found
    assert cpu.took < 4.0, f"{cpu.took:.2f}s; {cpu.why}"


def _reference_groups(prepared, threshold):
    """The old grouping: a union-find over every pair, best score per group."""
    parent = list(range(len(prepared)))

    def root(node):
        while parent[node] != node:
            node = parent[node]
        return node

    pairs = list(duplicates._scan(prepared, threshold))
    for i, j, _score in pairs:
        parent[root(i)] = root(j)
    members, top = {}, {}
    for index in range(len(prepared)):
        members.setdefault(root(index), []).append(index)
    for i, _j, score in pairs:
        top[root(i)] = max(top.get(root(i), 0.0), score)
    return sorted((group, top[root(group[0])]) for group in members.values() if len(group) > 1)


def _grouped(prepared, threshold):
    """The groups (member indexes) of two or more and each one's best score,
    from `_groups` over `_scan_blocks`, as `find_duplicates` reads them."""
    roots, top = duplicates._groups(len(prepared), duplicates._scan_blocks(prepared, threshold))
    members = {}
    for index, root in enumerate(roots):
        members.setdefault(root, []).append(index)
    return [(group, top[root]) for root, group in members.items() if len(group) > 1]


@pytest.mark.parametrize("threshold", [0.4, 0.72, 1.0])
@pytest.mark.parametrize("texts", ["numbered", "mixed"])
def test_groups_match_a_union_find_over_every_pair(threshold, texts):
    """L-world-class-410: groups and their best score are the old answer on
    both the dense path (numbered) and the prefix filter (mixed)."""
    if texts == "numbered":
        sample = _numbered(300, 5) + ["solo", "solo", ""]
    else:
        rng = random.Random(9)
        words = [f"w{n}" for n in range(400)]
        sample = [" ".join(rng.sample(words, rng.randint(2, 6))) for _ in range(300)] + ["x y", "x y z"]
    prepared = [duplicates._prepare(t) for t in sample]
    got = sorted(_grouped(prepared, threshold))
    assert [g for g, _s in got] == [g for g, _s in _reference_groups(prepared, threshold)]
    assert [s for _g, s in got] == pytest.approx([s for _g, s in _reference_groups(prepared, threshold)])


def test_millions_of_alike_pairs_group_in_seconds():
    """5,000 notes over 25 shared words had 11.5 million qualifying pairs and
    a 51 s `/tidy`; 2,500 such notes must group well inside 10 s."""
    rng = random.Random(3)
    words = [f"w{n}" for n in range(25)]
    sample = [f"note{n} " + " ".join(rng.sample(words, rng.randint(8, 14))) for n in range(2500)]
    prepared = [duplicates._prepare(t) for t in sample]
    cpu, groups = least_cpu(lambda: _grouped(prepared, 0.4), under=10.0)
    assert cpu.took < 10.0, f"{cpu.took:.2f}s; {cpu.why}"
    assert sum(len(g) for g, _s in groups) > 2000


def test_a_notebook_where_every_note_matches_holds_no_pair_list():
    """L-world-class-410: 5,000 templated notes (one shared vocabulary, so nearly
    every pair is a match) took the server from 339 MB to 1,685 MB during one
    `GET /tidy`, because `find_duplicates` kept every one of the 12 million
    pairs only to read each group's strongest. The group's best is now kept as
    the pairs arrive; the pairs never pile up."""
    import tracemalloc

    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from tessellate.core.database import Base, Entry

    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    rng = random.Random(11)
    words = "garden dentist budget recipe travel project meeting reading health idea invoice plan".split()
    with Session(engine) as session:
        session.add_all(Entry(content=f"Note {i}: " + " ".join(rng.choice(words) for _ in range(30))) for i in range(1200))
        session.commit()
        tracemalloc.start()
        groups = duplicates.find_duplicates(session)
        _cur, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
    assert len(groups) == 1 and groups[0]["count"] > 1150
    assert peak < 40e6, f"{peak / 1e6:.0f} MB"
