"""Find notes that say the same thing twice.

A notebook you actually use accumulates near-duplicates: the same thought
captured on two days, a note re-typed because the first one was hard to find,
a shopping list rewritten rather than edited.

Detection here is deliberately arithmetic rather than AI, normalise the text
and compare word overlap. That means it works with nothing running, it's
instant, and it's explainable: the score is a percentage of shared words, not
a black box. The AI's job comes later and is optional, at merge time, where
judgement genuinely helps.
"""

from __future__ import annotations

import itertools
import math
import re
import threading
from collections import Counter, OrderedDict, defaultdict
from collections.abc import Iterator

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core import text_memo
from tessellate.core.database import Entry, writes
from tessellate.core.read_scope import scope

# Below this, two notes are merely on the same topic rather than duplicates.
# Chosen high on purpose: a false positive invites someone to merge two notes
# that only looked alike, and that loses writing.
DEFAULT_THRESHOLD = 0.72

# How many notes one scan reads. It was 500 because every pair was compared
# (125,000 comparisons, over 25 s at the cap), which also meant a notebook past
# 500 notes never had its newer notes looked at, the ones most likely to repeat
# an older one. `_similar_pairs` below only compares notes that share one of
# their rarest words, so the cap is a memory bound now, not a time one.
MAX_SCAN = 5000


_NON_WORD = re.compile(r"[^\w\s]")
#: A figure as it was written, whole: "0.7", "130/80", "31:20", "8". Split at its
#: punctuation it left no word behind, so "Boiler pressure 0.7" and "Boiler
#: pressure 0.8" scored 1.0 and were offered as one note to merge.
_FIGURE = re.compile(r"(?<!\w)\d+(?:[.,:/]\d+)*")
#: "1. eggs", "2) milk": the number is the line's place, and the same list with dashes is the same list.
_LIST_MARK = re.compile(r"^[ \t]*\d{1,3}[.)](?=[ \t]+\S)[ \t]*", re.MULTILINE)


def _plain(text: str) -> str:
    return _LIST_MARK.sub("", text or "")


def normalise(text: str) -> str:
    """Lowercase, strip punctuation and collapse whitespace."""
    return " ".join(_parts(_plain(text)))


def _parts(plain: str) -> list[str]:
    return _NON_WORD.sub(" ", plain.lower()).split()


@text_memo.by_text(MAX_SCAN * 2)
def _prepare(text: str) -> tuple[str, frozenset[str]]:
    """What a pair comparison needs from one note, computed once per note.

    The scan used to call `similarity` on every pair, which normalised both
    texts every time: four regex passes per pair, so a notebook of n notes
    paid them n(n-1)/2 times over for n distinct texts (60 notes: 1,770 pairs,
    about 196 ms of a request that does nothing else).
    """
    plain = _plain(text)
    parts = _parts(plain)
    words = {word for word in parts if len(word) > 1 and not word.isdigit()}
    words.update(_FIGURE.findall(plain))
    return " ".join(parts), frozenset(words)


def _figures(text: str) -> set[str]:
    return set(_FIGURE.findall(_plain(text)))


def another_reading(a: str, b: str) -> bool:
    """The same words around a different figure: two readings, not one note twice."""
    if _figures(a) == _figures(b):
        return False
    return normalise(_FIGURE.sub(" ", _plain(a))) == normalise(_FIGURE.sub(" ", _plain(b)))


def _score(left: tuple[str | int, frozenset], right: tuple[str | int, frozenset]) -> float:
    if left[0] == right[0]:
        return 1.0
    a, b = left[1], right[1]
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def similarity(a: str, b: str) -> float:
    """0..1 overlap between two notes, by shared words (Jaccard).

    Identical text scores 1.0. Word order is ignored on purpose: "milk and
    eggs" and "eggs and milk" are the same shopping list.
    """
    return _score(_prepare(a), _prepare(b))


def _rarest_first(counts: Counter) -> dict[str, int]:
    """Each word's place in the one order, ranked once: a (count, word) key built per word per note was a third of the scan."""
    return {word: at for at, word in enumerate(sorted(counts, key=lambda word: (counts[word], word)))}


def _similar_pairs(
    prepared: list[tuple[str, frozenset[str]]], threshold: float
) -> Iterator[tuple[int, int, float]]:
    """Every pair `(i, j)`, i < j, scoring at least `threshold`, with its score.

    Not every pair is compared. With each note's words in one global order,
    rarest first, two sets with Jaccard >= t must share a word in the first
    `len - ceil(t * len) + 1` of the larger-or-equal one's *probing* prefix and
    the first `len - ceil(2t / (1 + t) * len) + 1` of the smaller one's
    *indexing* prefix, provided notes are visited smallest first (the prefix
    filter of set-similarity joins, as in PPJoin). So a note is compared only
    with earlier (smaller) notes that share one of its few rarest words, then
    the size bound and the exact score decide. The result is exactly what the
    all-pairs loop returned; only the pairs that could not qualify are never
    looked at. Notes with identical text are joined to the first copy only
    (same group, same score of 1.0, without k(k-1)/2 pairs for k copies).
    """
    document_frequency = Counter(word for _norm, words in prepared for word in words)
    index: dict[str, list[int]] = defaultdict(list)
    first_with_text: dict[str, int] = {}
    bound = 2 * threshold / (1 + threshold)
    rank = _rarest_first(document_frequency)
    for i in sorted(range(len(prepared)), key=lambda n: (len(prepared[n][1]), n)):
        norm, words = prepared[i]
        candidates: set[int] = set()
        if norm in first_with_text:
            candidates.add(first_with_text[norm])  # the same text: 1.0, even with no words
        else:
            first_with_text[norm] = i
        ordered = sorted(words, key=rank.__getitem__)
        size = len(ordered)
        probe = size - math.ceil(threshold * size - 1e-9) + 1
        for word in ordered[: max(probe, 0)]:
            candidates.update(index[word])
        keep = size - math.ceil(bound * size - 1e-9) + 1
        for word in ordered[: max(keep, 0)]:
            index[word].append(i)
        for j in candidates:
            if prepared[j][0] == norm:
                if first_with_text[norm] != j:
                    continue  # joined to the first copy already
            elif len(prepared[j][1]) < threshold * size:
                continue  # `j` is no larger than `i`: Jaccard <= |j| / |i|
            if norm == prepared[j][0]:
                score = 1.0
            else:
                # One intersection, the union from the sizes: `_score` does
                # the same sum with two set operations, and this is the line
                # every surviving candidate pays for.
                other = prepared[j][1]
                shared = len(words & other)
                score = shared / (size + len(other) - shared) if shared else 0.0
            if score >= threshold:
                yield (j, i, score) if j < i else (i, j, score)


#: The dense scan's budget, in multiply-adds (`n * n * vocabulary / 2`), and
#: how many of them cost what one candidate check in `_similar_pairs` costs.
#: Measured on the audit's 5,000-note notebook (305 distinct words, 144 a
#: note, load 12): the prefix filter checked about 8 million candidates and
#: took 160 s, because when every word is common no prefix is rare; the
#: dense scan's 3.8 billion multiply-adds took 1.2 s. On a real notebook's
#: long tail of rare words the prefix filter checks a few thousand and wins.
DENSE_MAX_WORK = 2e10
DENSE_PER_CANDIDATE = 500
#: Rows of the dense product per block: 512 x 5,000 float32 is 10 MB.
DENSE_BLOCK = 512
#: Rows of a block whose pairs are taken out at once.
DENSE_SLICE = 16
#: Prefix-filter pairs handed on at once, so they never all sit in a list.
SPARSE_CHUNK = 65_536


def _prefix_work(prepared: list[tuple[str, frozenset[str]]], threshold: float) -> tuple[int, int]:
    """(candidate checks the prefix filter would make at most, vocabulary size).

    The upper bound `_similar_pairs` would read: every probe word's whole
    posting list. Cheap beside either scan (one count and one partial sort per
    note), and what decides which of the two runs.
    """
    import heapq

    document_frequency = Counter(word for _norm, words in prepared for word in words)
    work = 0
    for _norm, words in prepared:
        size = len(words)
        probe = max(size - math.ceil(threshold * size - 1e-9) + 1, 0)
        if probe:
            work += sum(heapq.nsmallest(probe, (document_frequency[word] for word in words)))
    return work, sum(1 for count in document_frequency.values() if count > 1)


def _vocabulary(prepared: list[tuple[str, frozenset[str]]]) -> dict[str, int]:
    """A column for each word two or more notes hold: a word in one note adds
    nothing to any shared count (its size still counts, from `sizes`), and
    5,000 notes with a word of their own each made a 5,000-column matrix of
    one-off words (L-world-class-872)."""
    counts = Counter(word for _norm, words in prepared for word in words)
    vocabulary: dict[str, int] = {}
    for _norm, words in prepared:
        for word in words:
            if counts[word] > 1:
                vocabulary.setdefault(word, len(vocabulary))
    return vocabulary


def _word_matrix(prepared: list[tuple[str, frozenset[str]]], vocabulary: dict[str, int]):  # noqa: ANN202
    """One row a note, a 1.0 in the column of each word it holds."""
    import numpy as np

    matrix = np.zeros((len(prepared), len(vocabulary)), dtype=np.float32)
    for i, (_norm, words) in enumerate(prepared):
        if words:
            matrix[i, [vocabulary[word] for word in words if word in vocabulary]] = 1.0
    return matrix


def _similar_pairs_dense(
    prepared: list[tuple[str, frozenset[str]]], threshold: float
) -> Iterator[tuple[int, int, float]]:
    """Exactly `_similar_pairs`'s pairs, one at a time, from `_dense_blocks`."""
    for later, earlier, scores in _dense_blocks(prepared, threshold):
        yield from zip(earlier.tolist(), later.tolist(), scores.tolist())


def _dense_blocks(prepared: list[tuple[str, frozenset[str]]], threshold: float):  # noqa: ANN202
    """`_similar_pairs`'s pairs as arrays (later note, earlier note, score), a
    block at a time, by one matrix product per block.

    Each note is a row of 0s and 1s over the notebook's words; a block of rows
    times the earlier rows' transpose is every pair's shared-word count at
    once (float32 is exact far past any note's length). The score is the
    same division `_similar_pairs` makes, in float64, so a pair at the
    threshold lands on the same side. Same text is a star from the first copy,
    as there, including texts with no words at all. Arrays, not tuples: at
    5,000 notes sharing their words every pair matches, 12.5 million, and a
    Python step per pair took 31 s (L-world-class-872).
    """
    import numpy as np

    vocabulary = _vocabulary(prepared)
    n = len(prepared)
    first_with_text: dict[str, int] = {}
    text_of = np.empty(n, dtype=np.int64)
    copies: list[tuple[int, int]] = []
    for i, (norm, _words) in enumerate(prepared):
        if norm in first_with_text:
            copies.append((i, first_with_text[norm]))
        else:
            first_with_text[norm] = i
        text_of[i] = first_with_text[norm]
    if copies:
        later, earlier = (np.array(side, dtype=np.int64) for side in zip(*copies))
        yield later, earlier, np.ones(len(copies))
    if not vocabulary or n < 2:
        return
    matrix = _word_matrix(prepared, vocabulary)
    sizes = np.array([len(words) for _norm, words in prepared], dtype=np.float64)
    sizes32 = sizes.astype(np.float32)
    for start in range(1, n, DENSE_BLOCK):
        stop = min(n, start + DENSE_BLOCK)
        shared = matrix[start:stop] @ matrix[:stop].T
        union = sizes32[start:stop, None] + sizes32[None, :stop] - shared
        #: A loose test in float32 over the block (counts are whole numbers,
        #: so half a word of slack loses no pair), then the exact score in
        #: float64 for the ones that pass: the division `_similar_pairs` makes.
        near = shared >= threshold * union - 0.5
        near[:, :start] &= union[:, :start] > 0
        near[:, start:stop] &= np.tri(stop - start, k=-1, dtype=bool) & (union[:, start:stop] > 0)
        #: The pairs leave a few rows at a time, so the arrays a slice makes
        #: stay small even when every pair matches (L-world-class-410).
        for top in range(0, stop - start, DENSE_SLICE):
            rows, cols = np.nonzero(near[top : top + DENSE_SLICE])
            rows += top
            later = rows + start
            common = shared[rows, cols].astype(np.float64)
            scores = np.divide(common, sizes[later] + sizes[cols] - common, out=np.zeros_like(common), where=common > 0)
            keep = (scores >= threshold) & (text_of[later] != text_of[cols])  # same text: yielded above
            yield later[keep], cols[keep], scores[keep]


def _scan(prepared: list[tuple[str, frozenset[str]]], threshold: float) -> Iterator[tuple[int, int, float]]:
    """`_scan_blocks`'s pairs one at a time, (earlier, later, score)."""
    for later, earlier, scores in _scan_blocks(prepared, threshold):
        yield from zip(earlier.tolist(), later.tolist(), scores.tolist())


def _scan_blocks(prepared: list[tuple[str, frozenset[str]]], threshold: float):  # noqa: ANN202
    """The pairs as array blocks (later, earlier, score): the prefix filter, or
    the dense product when every word is common.

    ARCH-11 (audit 2026-10-05): `/duplicates` took 86 s on a notebook whose
    5,000 notes shared a vocabulary of a few hundred words, the case where the
    prefix filter compares nearly every pair one at a time in Python.
    """
    import numpy as np

    work, words = _prefix_work(prepared, threshold)
    dense = len(prepared) ** 2 * words / 2
    if dense <= DENSE_MAX_WORK and dense < work * DENSE_PER_CANDIDATE:
        yield from _dense_blocks(prepared, threshold)
        return
    pairs = _similar_pairs(prepared, threshold)
    while chunk := list(itertools.islice(pairs, SPARSE_CHUNK)):
        earlier, later, scores = zip(*chunk)
        yield np.array(later, dtype=np.int64), np.array(earlier, dtype=np.int64), np.array(scores, dtype=np.float64)


def _groups(n: int, blocks) -> tuple[list[int], dict[int, float]]:  # noqa: ANN001
    """Union-find over array blocks of pairs: each note's group (its root) and
    each group's strongest pair. Only pairs that join two groups take a Python
    step; the rest are array operations (L-world-class-410, 872)."""
    import numpy as np

    parent = np.arange(n)
    best = np.zeros(n)
    for later, earlier, scores in blocks:
        if not len(scores):
            continue
        left, right = parent[later], parent[earlier]  # roots: `parent` is kept flat
        np.maximum.at(best, left, scores)
        apart = left != right
        #: Each distinct pair of roots once, as one int64 key (a 2-D unique sorts
        #: rows as records, 9 of 10 s at 5,000 notes).
        keys = np.unique(np.minimum(left[apart], right[apart]) * n + np.maximum(left[apart], right[apart]))
        up = parent.tolist()
        for a, b in zip((keys // n).tolist(), (keys % n).tolist()):
            while up[a] != a:
                up[a] = a = up[up[a]]
            while up[b] != b:
                up[b] = b = up[up[b]]
            if a != b:
                up[a] = b
                best[b] = max(best[a], best[b])
        parent = np.array(up)
        while True:
            flat = parent[parent]
            if (flat == parent).all():
                break
            parent = flat
        np.maximum.at(best, parent, best)
    roots = parent.tolist()
    return roots, {r: float(best[r]) for r in set(roots)}


#: How much of each note a duplicate group carries. The screen shows a
#: 160-character preview (`renderDuplicateGroups`), and the merge reads the
#: notes by id; the whole text of up to 500 groups was 8.2 MB in one response
#: on the audit's notebook (ARCH-11).
GROUP_TEXT_CHARS = 1000

#: How many of a group's notes one response carries (L-general-2210, audit P-9: one group of 1,200 near-identical
#: notes was 1.1 MB gzipped). The merge takes at most 20 ids (`MergeBody`), so a longer list was never usable
#: whole; `count` says how many notes the group really holds.
GROUP_ENTRIES_MAX = 20


#: The last scan: `key` (whose rows, which version of the notes, the threshold) and its `groups`; `opened`, the key the
#: Duplicates screen itself last asked by, which is what `api/remarks_warm.py` builds again after a write.
GROUPS_MEMO: dict = {}
text_memo.register(GROUPS_MEMO.clear)


def kept_duplicates(session: Session, threshold: float = DEFAULT_THRESHOLD, *, opened: bool = False) -> list[dict]:
    """`find_duplicates`, kept until a note changes (the scan's own job-run row does not count): each next page re-ran it
    (L-general-158: 0.16 s at 2,000 notes), and Tidy's count ran it beside the list's (L-general-6366)."""
    key = (scope(session), writes(Entry), threshold)
    groups = GROUPS_MEMO.get("groups")
    if GROUPS_MEMO.get("key") != key or groups is None:
        groups = find_duplicates(session, threshold)
        GROUPS_MEMO.update(key=key, groups=groups)
    if opened:
        GROUPS_MEMO["opened"] = key
    return groups


def find_duplicates(
    session: Session, threshold: float = DEFAULT_THRESHOLD
) -> list[dict]:
    """Groups of notes that look like the same note, most similar first.

    Private notes are excluded: reporting one as a duplicate would reveal both
    that it exists and roughly what it says.
    """
    #: The four columns a group shows, not whole notes: hydrating 2,000 of them was a tenth of the scan.
    entries = session.execute(
        select(Entry.id, Entry.content, Entry.created_at, Entry.tags)
        .where(
            Entry.is_deleted == False,  # noqa: E712
            Entry.is_private == False,  # noqa: E712
        )
        .order_by(Entry.id)
        .limit(MAX_SCAN)
    ).all()

    # Union-find, so three notes that each match the others become one group of
    # three rather than three overlapping pairs the user has to reconcile; the
    # strongest pair in each group is kept as the groups merge, not read off a
    # dict of every pair (12.5 million at 5,000 notes, 2 GB, L-world-class-410).
    prepared = [_prepare(entry.content) for entry in entries]
    roots, top = _groups(len(entries), _scan_blocks(prepared, threshold))

    grouped: dict[int, list] = {}
    for entry, group in zip(entries, roots):
        grouped.setdefault(group, []).append(entry)

    groups = []
    for group, members in grouped.items():
        if len(members) < 2:
            continue
        groups.append(
            {
                "similarity": round(top[group], 3),
                "count": len(members),
                "entries": [
                    {
                        "id": m.id,
                        "content": (m.content or "")[:GROUP_TEXT_CHARS],
                        "created_at": m.created_at.isoformat(),
                        "tags": m.tags,
                    }
                    for m in sorted(members, key=lambda m: m.id)[:GROUP_ENTRIES_MAX]
                ],
            }
        )
    groups.sort(key=lambda g: -g["similarity"])
    return groups


#: How many of the newest notes a save compares itself against (no model).
SAVE_SCAN = 500
#: A note longer than this is prepared again at each save, so the kept words stay a few MB.
KEPT_TEXT_CHARS = 8_000

#: The last notes compared: each save read the same 500 again and prepared them again, 43% of a
#: save at 2,000 notes (L-general-6366). Only this process's own hashes are kept, of the text
#: and of its words, so a note made private later has left nothing here that can be read.
_kept: OrderedDict[int, tuple[int, frozenset[int]]] = OrderedDict()
_kept_lock = threading.Lock()


def _prepare_saved(text: str) -> tuple[int, frozenset[int]]:
    """`_prepare` in hashes, which `_score` compares just as it does words."""
    key = hash(text)
    with _kept_lock:
        found = _kept.get(key)
        if found is not None:
            _kept.move_to_end(key)
            return found
    norm, words = _prepare(text)
    made = hash(norm), frozenset(map(hash, words))
    if len(text or "") <= KEPT_TEXT_CHARS:
        with _kept_lock:
            _kept[key] = made
            while len(_kept) > 2 * SAVE_SCAN:
                _kept.popitem(last=False)
    return made


def closest(session: Session, entry: Entry, threshold: float = DEFAULT_THRESHOLD) -> tuple[Entry, float] | None:
    """The saved note whose words `entry` mostly repeats, as `(other, score)`,
    or None: the save-time check that needs no embedder (L-general-605).
    A private note neither matches nor is matched, as in `find_duplicates`."""
    if entry.is_private:
        return None
    mine = _prepare_saved(entry.content)
    best: tuple[int, float] | None = None
    others = session.execute(
        select(Entry.id, Entry.content)
        .where(Entry.id != entry.id, Entry.is_deleted == False, Entry.is_private == False)  # noqa: E712
        .order_by(Entry.id.desc())
        .limit(SAVE_SCAN)
    )
    for other_id, content in others:
        score = _score(mine, _prepare_saved(content))
        if score >= threshold and (best is None or score > best[1]):
            best = (other_id, score)
    other = session.get(Entry, best[0]) if best else None
    return (other, best[1]) if other is not None else None
