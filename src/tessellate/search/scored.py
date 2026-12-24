"""A candidate row's three scores and their blend: the cheap half of ranking.

Apart from `engine` so a search can order every candidate and write up (title,
quoted line, explanation) only the rows it returns (L-general-797).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from tessellate.search.index_store import ENTRY_KINDS

#: How the three signals are weighted into one order. Keyword relevance leads
#: because it is the signal that is always there: a notebook with no embedding
#: backend still has to rank well, and an app whose search quality depends on a
#: model being warm is not an offline app. Cosine is the second because it is
#: what finds the note you cannot remember the words of. Graph proximity is
#: deliberately the smallest: it is context, not evidence, the same judgement
#: `search_manager.graph_expansion` already makes by appending rather than
#: interleaving its neighbours.
WEIGHTS = {"bm25": 0.5, "cosine": 0.35, "graph": 0.15}

#: Below this blended score a hit is noise and is dropped rather than shown at
#: the bottom of the list. Deliberately low: the keyword index only returns
#: rows that matched at all, so this is a floor against near-zero graph-only
#: dust, not a relevance opinion.
MIN_SCORE = 0.01


def normalised_bm25(raw: float, best: float) -> float:
    """FTS5's bm25 as a 0-to-1 score, best in this result set being 1.

    bm25() is negative and lower-is-better, which is neither comparable with a
    cosine nor renderable. Dividing by the best score in the same result set
    keeps the *order* exactly as FTS5 ranked it while putting it on the scale
    the other two signals live on. Deliberately relative: an absolute mapping
    would need a constant that depends on notebook size and document length,
    which is precisely the tuning-per-notebook that RRF exists to avoid
    elsewhere in this app.
    """
    if best == 0:
        return 0.0
    return max(0.0, min(1.0, raw / best))


@dataclass(slots=True)
class Scored:
    """A candidate row with its three scores and its place in the order, before it is written up as a `Hit`."""

    row: dict
    scores: dict[str, float]
    score: float
    hop: int | None

    @property
    def kind(self) -> str:
        return self.row["kind"]

    @property
    def ref_id(self) -> int:
        return self.row["ref_id"]


def score_for(row, best_raw: float, filters_only: bool, cosines: dict, hops: dict) -> Scored | None:  # noqa: ANN001
    """One row with its blended score, or None when it scores too low."""
    is_entry = row["kind"] in ENTRY_KINDS
    hop = hops.get(row["ref_id"]) if is_entry else None
    scores = {
        "bm25": normalised_bm25(row["score"], best_raw),
        "cosine": max(0.0, cosines.get(row["ref_id"] if is_entry else (row["kind"], row["ref_id"]), 0.0)),
        "graph": (1.0 / (1 + hop)) if hop else 0.0,
    }
    blended = sum(WEIGHTS[name] * value for name, value in scores.items())
    if filters_only:
        # A filter matched, nothing was ranked: every row is equally an
        # answer, and MIN_SCORE would throw the whole list away.
        blended = max(blended, MIN_SCORE)
    # Three floats from three subsystems: a NaN here would sort
    # unpredictably and do its damage nowhere near its cause, which is a
    # shape this project has already paid an afternoon for once.
    if not math.isfinite(blended) or blended < MIN_SCORE:
        return None
    return Scored(row, scores, blended, hop)
