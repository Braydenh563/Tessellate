"""The notes an answer the app wrote was read from, as its evidence."""

from __future__ import annotations

from tessellate.ai import grounding


def cites_event(rows: list[dict]) -> dict:
    """The notes a listed answer found, as its grounding: the "Cites N notes" button under it (L-chat-372).
    `exact`: the rows are the notes the reader listed, not sentences matched after the fact."""
    return {"type": "grounding", "sentences": rows, "next": [], "support": grounding.composed_support(None, rows), "exact": True}
