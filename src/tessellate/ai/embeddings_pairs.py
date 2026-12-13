"""Vector comparison helpers (split from embeddings.py, L624): cosine
similarity and the blocked pair searches the graph and the Connections
panel use. Pure numpy; numpy is imported inside each function so importing
this module never pulls it in."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import numpy as np

logger = logging.getLogger("tessellate.embeddings")


def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    """1.0 = same direction, 0.0 = unrelated. Zero vectors score 0."""
    import numpy as np

    norms = float(np.linalg.norm(a)) * float(np.linalg.norm(b))
    if norms == 0.0:
        return 0.0
    return float(np.dot(a, b) / norms)


#: How many notes' vectors to compare against the rest at a time.
#:
#: "All pairs at once" is the obvious way to write this and the reason it is
#: not written that way: `vectors @ vectors.T` allocates an N×N float matrix,
#: and `np.triu` of it allocates a second. At 5,000 notes that is 400 MB for a
#: graph refresh, at 10,000 it is 1.6 GB, and the notebook this app is built
#: for is explicitly allowed to get that big (ANALYSIS.md §34 scale-tests it).
#: A row block at a time is the same arithmetic with a ceiling on the memory.
SIMILARITY_BLOCK = 512


def similar_pairs(
    vectors: dict[int, np.ndarray], threshold: float, per_node: int | None = None
) -> list[tuple[int, int, float]]:
    """Every pair of ids scoring at or above `threshold`, best first.

    `per_node` keeps only each id's `per_node` best partners (a pair stays if
    it is in either end's), found block by block, so the result is at most
    n * per_node pairs rather than up to n^2 / 2 (GRAPH_PLAN 518 (4)).

    Vectors of a width other than the majority's are dropped rather than
    stacked: a notebook part-way through an embedding-model change holds both
    widths at once, and `np.stack` on a ragged list raises, which took out the
    graph and the link suggestions entirely rather than degrading them.
    """
    if not vectors:
        return []

    import numpy as np

    by_width: dict[int, list[int]] = {}
    for node_id, vector in vectors.items():
        by_width.setdefault(vector.shape[0], []).append(node_id)
    # The width most of the notebook is on. Everything else is mid-reindex.
    widest = max(by_width, key=lambda w: len(by_width[w]))
    ids = sorted(by_width[widest])
    if len(ids) < 2:
        return []

    matrix = np.stack([vectors[node_id] for node_id in ids]).astype("float32")
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    matrix /= np.where(norms == 0, 1.0, norms)

    found: list[tuple[int, int, float]] = []
    if per_node:
        keep = min(per_node, len(ids) - 1)
        best: dict[tuple[int, int], float] = {}
        for start in range(0, len(ids), SIMILARITY_BLOCK):
            scores = matrix[start : start + SIMILARITY_BLOCK] @ matrix.T
            rows = np.arange(scores.shape[0])
            scores[rows, rows + start] = -np.inf
            top = np.argpartition(-scores, keep - 1, axis=1)[:, :keep]
            for row, cols in enumerate(top):
                for col in cols:
                    score = float(scores[row, col])
                    if score >= threshold:
                        left, right = sorted((start + row, int(col)))
                        best[(left, right)] = score
        found = [(ids[a], ids[b], score) for (a, b), score in best.items()]
        found.sort(key=lambda pair: pair[2], reverse=True)
        return found
    for start in range(0, len(ids), SIMILARITY_BLOCK):
        block = matrix[start : start + SIMILARITY_BLOCK]
        scores = block @ matrix.T
        # Keep each pair once: only look to the right of the diagonal.
        rows, cols = np.where(scores >= threshold)
        for row, col in zip(rows, cols):
            left = start + int(row)
            right = int(col)
            if right <= left:
                continue
            found.append((ids[left], ids[right], float(scores[row, col])))

    found.sort(key=lambda pair: pair[2], reverse=True)
    return found


def _same_width(derived: dict, notes: dict) -> tuple[list[int], list[str]]:
    """Note ids and derived keys whose vectors have the commonest note width."""
    widths: dict[int, int] = {}
    for vector in notes.values():
        widths[vector.shape[0]] = widths.get(vector.shape[0], 0) + 1
    width = max(widths, key=lambda w: widths[w])
    dropped = sum(n for w, n in widths.items() if w != width) + sum(1 for v in derived.values() if v.shape[0] != width)
    if dropped:
        # Two backends' vectors side by side (a model switch mid-re-embed):
        # the minority is left out of the lines, which should show somewhere.
        logger.info("similarity: left out %d vectors not %d wide (widths seen: %s)", dropped, width, sorted(widths))
    return sorted(i for i, v in notes.items() if v.shape[0] == width), sorted(k for k, v in derived.items() if v.shape[0] == width)


def _keep_best(best: dict[tuple, float], key: str, scores, candidates: list, threshold: float, per_node: int) -> None:
    """One derived node's `per_node` best partners at or above `threshold`, into `best`."""
    import numpy as np

    keep = min(per_node, len(candidates) - 1)
    for col in np.argpartition(-scores, keep - 1)[:keep]:
        score = float(scores[col])
        if score < threshold:
            continue
        other = candidates[int(col)]
        pair = (key, other) if isinstance(other, int) or key < other else (other, key)
        best[pair] = max(score, best.get(pair, -1.0))


def derived_pairs(
    derived: dict[str, np.ndarray],
    notes: dict[int, np.ndarray],
    threshold: float,
    per_node: int,
    skip: set[tuple[str, int]] = frozenset(),
) -> list[tuple[str, int | str, float]]:
    """Pairs scoring at or above `threshold` where at least one end is a
    derived vector (a document's or an entity's, the mean of its notes').

    A separate sweep from `similar_pairs`: it keeps each derived node's own
    `per_node` best partners, so the note-to-note pairs never use up its
    places. `skip` holds (node, note) pairs already joined by what made the
    vector, a document is trivially like the notes attached to it. Best first;
    a derived-to-derived pair is kept once, the lower key as the source.
    """
    import numpy as np

    if not derived or not notes:
        return []
    note_ids, keys = _same_width(derived, notes)
    if not note_ids or not keys:
        return []

    def unit(rows: list[np.ndarray]) -> np.ndarray:
        matrix = np.stack(rows).astype("float32")
        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
        return matrix / np.where(norms == 0, 1.0, norms)

    candidates: list[int | str] = [*note_ids, *keys]
    everything = unit([*(notes[i] for i in note_ids), *(derived[k] for k in keys)])
    column = {note: col for col, note in enumerate(note_ids)}
    joined: dict[str, set[int]] = {}
    for node, note in skip:
        joined.setdefault(node, set()).add(note)
    best: dict[tuple, float] = {}
    for start in range(0, len(keys), SIMILARITY_BLOCK):
        block = keys[start : start + SIMILARITY_BLOCK]
        scores = everything[len(note_ids) + start : len(note_ids) + start + len(block)] @ everything.T
        for row, key in enumerate(block):
            scores[row, len(note_ids) + start + row] = -np.inf
            scores[row, [column[n] for n in joined.get(key, ()) if n in column]] = -np.inf
            _keep_best(best, key, scores[row], candidates, threshold, per_node)
    return sorted(((a, b, s) for (a, b), s in best.items()), key=lambda t: t[2], reverse=True)
