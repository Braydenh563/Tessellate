"""One forgotten connection a day: two old notes about the same thing, never linked (L-general-697).

Made of checkable facts, like the faded-note picker (`ai/resurface.py`): both notes are
public and at least a month old, were written at least two months apart, are not linked
either way, and their stored vectors are close. No model is asked, so it works with none
loaded; with no vectors there is nothing to say. The day's pair is stable within the day.
"""

from __future__ import annotations

import hashlib
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core.database import EmbeddingRecord, Entry, EntryLink

#: Notes this old only: a note from this week is not forgotten.
MIN_AGE_DAYS = 30
#: How far apart the two were written: close in time is one train of thought, not a rediscovery.
MIN_GAP_DAYS = 60
#: Cosine to count as the same subject.
MIN_SIMILARITY = 0.6
#: The newest notes compared, so the pairwise matrix stays small.
POOL = 400
#: The best pairs the day's choice is made among.
TOP = 5


def _naive(entry: Entry) -> datetime:
    """The note's creation time without a zone, so stored and pinned clocks compare."""
    return entry.created_at.replace(tzinfo=None)


def _candidates(session: Session, today: date) -> tuple[list[Entry], dict[int, bytes]]:
    """Old public notes with a vector of the first one's size, newest first, and those vectors."""
    cutoff = datetime.combine(today, datetime.min.time()) - timedelta(days=MIN_AGE_DAYS)
    entries = session.scalars(
        select(Entry)
        .where(Entry.is_private.is_(False), Entry.is_deleted.is_(False), Entry.created_at <= cutoff)
        .order_by(Entry.created_at.desc())
        .limit(POOL)
    ).all()
    blobs = {
        row.entry_id: row.embedding
        for row in session.scalars(select(EmbeddingRecord).where(EmbeddingRecord.entry_id.in_([e.id for e in entries])))
    }
    entries = [e for e in entries if e.id in blobs]
    size = len(blobs[entries[0].id]) if entries else 0
    return [e for e in entries if len(blobs[e.id]) == size], blobs


def _pairs(session: Session, entries: list[Entry], blobs: dict[int, bytes], skip: frozenset) -> list[tuple[float, int, int]]:
    """(cosine, i, j) for every pair that is close, far apart in time, unlinked and not dismissed."""
    import numpy as np

    from tessellate.ai.embeddings import bytes_to_vector

    matrix = np.stack([bytes_to_vector(blobs[e.id]) for e in entries]).astype("float64")
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    matrix = matrix / np.where(norms == 0, 1, norms)
    sims = matrix @ matrix.T
    ids = {e.id for e in entries}
    linked = {
        tuple(sorted(pair))
        for pair in session.execute(select(EntryLink.source_entry_id, EntryLink.target_entry_id)).all()
        if pair[0] in ids and pair[1] in ids
    }
    found = []
    for i in range(len(entries)):
        for j in range(i + 1, len(entries)):
            key = tuple(sorted((entries[i].id, entries[j].id)))
            apart = abs((_naive(entries[i]) - _naive(entries[j])).days) >= MIN_GAP_DAYS
            if sims[i, j] >= MIN_SIMILARITY and apart and key not in linked and key not in skip:
                found.append((float(sims[i, j]), i, j))
    return found


def pick(session: Session, today: date, skip: frozenset[tuple[int, int]] = frozenset()) -> tuple[Entry, Entry, float] | None:
    """The day's pair and its cosine, or None. `skip` holds pairs the person dismissed (sorted ids)."""
    entries, blobs = _candidates(session, today)
    if len(entries) < 2:
        return None
    found = _pairs(session, entries, blobs, skip)
    if not found:
        return None
    found.sort(key=lambda row: (-row[0], row[1], row[2]))
    best = found[:TOP]
    seed = int(hashlib.sha256(today.isoformat().encode()).hexdigest(), 16)
    sim, i, j = best[seed % len(best)]
    older, newer = sorted((entries[i], entries[j]), key=_naive)
    return older, newer, sim
