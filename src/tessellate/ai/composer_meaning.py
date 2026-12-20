"""A sentence's match by meaning against the question, as the composer's scorer reads it (L-chat-719).

Retrieval finds notes by meaning (their `match_info` says so and scores it); the
scorer reads sentences by words (BM25), so a note found by meaning alone had no
sentence that scored and could never lead, and inside a found note the sentence
that shared a word beat the one that meant the question. With the embedder
running, each sentence of a note found by meaning is read against the question
by cosine and the match adds to its score. No embedder, no change: the scorer
reads words as before."""

from __future__ import annotations

import contextvars
import math
from dataclasses import dataclass, field

from tessellate.ai import note_rank

#: Sentences read by meaning in one answer: the notes found by meaning, in their order, up to this many.
MAX_SENTENCES = 160
#: Below this cosine a sentence is not about the question; above it, the gain grows to `WEIGHT` at 1.0.
FROM_COSINE = 0.35
#: Worth about a title match and a word or two of BM25 at the top, so a meaning match can lead and a lone shared word does not outweigh it.
WEIGHT = 3.0


@dataclass
class Reader:
    """The question and the embedder for this answer; vectors are kept for the answer's other passes."""

    question: str
    embed: object
    vectors: dict[str, list[float] | None] = field(default_factory=dict)
    read: dict[tuple, dict] = field(default_factory=dict)

    def cosines(self, texts: list[str]) -> dict[str, float]:
        wanted = [t for t in dict.fromkeys([self.question, *texts]) if t not in self.vectors]
        if wanted:
            try:
                made = list(self.embed(wanted))  # type: ignore[operator]
            except Exception:  # noqa: BLE001  # no vectors is a state, not an error
                made = []
            for text, vector in zip(wanted, made, strict=False):
                self.vectors[text] = _unit(vector)
        asked = self.vectors.get(self.question)
        if asked is None:
            return {}
        return {t: sum(a * b for a, b in zip(asked, v, strict=False)) for t in texts if (v := self.vectors.get(t)) is not None}


def _unit(vector) -> list[float] | None:  # noqa: ANN001
    if vector is None:
        return None
    values = [float(x) for x in vector]
    norm = math.sqrt(sum(x * x for x in values))
    return [x / norm for x in values] if norm else None


READER: contextvars.ContextVar[Reader | None] = contextvars.ContextVar("composer_meaning_reader", default=None)


def reader(question: str, embed) -> Reader | None:  # noqa: ANN001
    """The turn's reader, or None with no embedder (match by meaning off)."""
    return Reader(question, embed) if embed is not None else None


def _found_by_meaning(view) -> bool:  # noqa: ANN001
    info = view.note.get("match_info") or {}
    return info.get("type") in ("semantic", "hybrid") and isinstance(info.get("score"), (int, float))


def leading(views: list) -> set[int]:
    """The ids of the notes found by meaning that stand at or above the search's floor: they stay in whatever the words say."""
    return note_rank.near_best([v.note for v in views])


def gains(views: list) -> dict[tuple, float]:
    """`{sentence.key: gain}` for the sentences of the notes found by meaning; {} with no embedder."""
    reader = READER.get()
    if reader is None or reader.embed is None:
        return {}
    seen = tuple(id(v) for v in views)
    if seen not in reader.read:
        sentences = [s for v in views if _found_by_meaning(v) for s in v.sentences][:MAX_SENTENCES]
        cosines = reader.cosines([s.text for s in sentences]) if sentences else {}
        reader.read[seen] = {s.key: WEIGHT * (cosines[s.text] - FROM_COSINE) / (1.0 - FROM_COSINE) for s in sentences if cosines.get(s.text, 0.0) > FROM_COSINE}
    return reader.read[seen]


def behind(sentence, views: list) -> bool:  # noqa: ANN001
    """Whether a sentence stands behind the best one by meaning (under `MEANING_SHARE` of its gain), where any
    sentence of a note found by meaning means the question; False when none does or there is no embedder.
    The digest's order puts the sentences that mean the question before the ones that only share its words."""
    found = gains(views)
    best = max(found.values(), default=0.0)
    return best > 0 and found.get(sentence.key, 0.0) < note_rank.share() * best
