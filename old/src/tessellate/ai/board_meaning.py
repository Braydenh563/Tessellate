"""Find board text by meaning when its words do not match (L-whiteboard-149).

`search_whiteboard` scans the text boxes in Python, so "the launch checklist" found nothing on a
board whose box says "ship day to-do". When the typed words and their related words both find
nothing, the text boxes are read by meaning: each box's vector (cached by its exact text, so a
box is embedded once) against the question's, kept when the cosine clears the search's own floor.
No stored index: a board's boxes are few, and a stale index would be a second thing to keep true.
Nothing is returned when the embedding model is not ready, and the caller's answer stays "none".
"""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Sequence
from threading import Lock

import numpy as np

from tessellate.core import text_memo

#: Boxes embedded for one question, and vectors kept between questions.
EMBED_PER_QUERY = 200
CACHE_MAX = 2000
BOX_CHARS = 400
_cache: OrderedDict[tuple[str, str], np.ndarray] = OrderedDict()
_lock = Lock()


def forget() -> None:
    with _lock:
        _cache.clear()


text_memo.register(forget)


def _unit(vector) -> np.ndarray | None:  # noqa: ANN001
    if vector is None:
        return None
    array = np.asarray(vector, dtype="float32")
    norm = float(np.linalg.norm(array))
    return array / norm if norm else None


def _vectors(embeddings, texts: list[str]) -> list[np.ndarray | None]:  # noqa: ANN001
    backend = embeddings.backend_id()
    out: list[np.ndarray | None] = [None] * len(texts)
    missing: list[int] = []
    with _lock:
        for i, text in enumerate(texts):
            hit = _cache.get((backend, text))
            if hit is not None:
                _cache.move_to_end((backend, text))
                out[i] = hit
            else:
                missing.append(i)
    made = embeddings.embed_many([texts[i] for i in missing]) if missing else []
    with _lock:
        for i, vector in zip(missing, made):
            unit = _unit(vector)
            if unit is not None:
                out[i] = _cache[(backend, texts[i])] = unit
        while len(_cache) > CACHE_MAX:
            _cache.popitem(last=False)
    return out


def by_meaning(query: str, rows: Sequence[tuple[object, str]], embeddings) -> list[object]:  # noqa: ANN001
    """The keys of `rows` (key, text) whose text is about `query`, closest first; [] when the model is not ready."""
    if embeddings is None or not rows or not embeddings.is_ready():
        return []
    from tessellate.search import search_manager

    asked = _unit(search_manager.query_vector(embeddings, query))
    if asked is None:
        return []
    rows = rows[:EMBED_PER_QUERY]
    scored = []
    for (key, _), unit in zip(rows, _vectors(embeddings, [text[:BOX_CHARS] for _, text in rows])):
        if unit is not None and unit.shape == asked.shape:
            scored.append((float(unit @ asked), key))
    if not scored:
        return []
    values = [s for s, _ in scored]
    least, margin = search_manager.configured_thresholds()
    floor = least if len(values) < search_manager.RELATIVE_MIN_CANDIDATES else max(least, float(np.mean(values) + margin * np.std(values)))
    return [key for score, key in sorted(scored, key=lambda p: -p[0]) if score >= floor]


def text_boxes(session, term: str, title_of, clip, chars: int) -> list[dict]:  # noqa: ANN001
    """`search_whiteboard`'s rows for the text boxes about `term`; none without a ready embedding model."""
    import json

    from sqlalchemy import select

    from tessellate.core import deps
    from tessellate.core.database import WhiteboardObject

    boxes = {}
    for obj in session.scalars(select(WhiteboardObject).where(WhiteboardObject.kind == "text")):
        try:
            text = str(json.loads(obj.data).get("content") or "").strip()
        except (TypeError, ValueError, AttributeError):
            continue
        if text:
            boxes[obj.id] = (obj, text)
    found = by_meaning(term, [(oid, text) for oid, (_, text) in boxes.items()], deps.get_embeddings())
    return [{"board_id": boxes[o][0].board_id, "board_title": title_of(session, boxes[o][0].board_id), "object_id": o, "text": clip(boxes[o][1], chars)} for o in found]
