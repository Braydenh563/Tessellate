"""Which answer layout a chat answer carries (L-chat-633; the shape is `ai/answer_layout.py`).

Read from what the turn already computed, never from the words a model wrote, so the block is the
same with the model on or off (CHAT_PLAN decision 75: it assists the answer, it never replaces it):

- a counted answer whose rows each name a note ("my longest notes") is a **table**, note and figure;
- the newest notes ("show me the last 12 notes I wrote") are **cards**, in the answer's order.

The Statistics tiles stay `reply_panel`'s ("statistics"), which reads the live page.
"""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from tessellate.ai import answer_layout

_NOTE_LINK = re.compile(r"#/notes/(\d+)")
_WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)*")

#: What a counted row's figure is, by the answer's kind; any other kind's is a count.
_FIGURE = {"longest-notes": "Words", "shortest-notes": "Words", "word-count": "Words", "most-linked": "Links"}

#: A layout for a list of one is the sentence again: two or more earn a block.
_AT_LEAST = 2


def _table(stats: dict) -> dict | None:
    rows = [f for f in stats.get("facts") or [] if isinstance(f, dict) and isinstance(f.get("id"), int) and f.get("label")]
    if len(rows) < _AT_LEAST:
        return None
    figure = _FIGURE.get(str(stats.get("kind") or ""), "Count")
    columns = [{"key": "note", "label": "Note"}] + ([{"key": "figure", "label": figure, "align": "end"}] if any(isinstance(f.get("count"), int) for f in rows) else [])
    return answer_layout.table(f"{len(rows)} notes", columns, [{"note": f["label"], "figure": f.get("count", ""), "id": f["id"]} for f in rows])


def _meta(out) -> str:  # noqa: ANN001
    #: The row's own count when the list sent one, else the words of its text, marks off (the card's `wordCount`).
    words = out.word_count or len(_WORD.findall(out.content or ""))
    when = out.created_at.strftime("%-d %B %Y") if getattr(out, "created_at", None) else ""
    return " · ".join(x for x in (out.category if out.category != "Uncategorised" else "", when, f"{words:,} {'word' if words == 1 else 'words'}" if words else "") if x)


def _cards(session: Session, answer_text: str) -> dict | None:
    from tessellate.ai.composer_frame import note_title
    from tessellate.api.entry_out import to_out_bulk  # avoids a route-module cycle
    from tessellate.repo import notes as notes_repo

    ids = list(dict.fromkeys(int(n) for n in _NOTE_LINK.findall(answer_text or "")))[: answer_layout.MAX_ITEMS]
    entries = [e for e in (notes_repo.find(session, i) for i in ids) if e is not None and not e.is_deleted and not e.is_private]
    if len(entries) < _AT_LEAST:
        return None
    items = []
    for out in to_out_bulk(session, entries):
        _, _, body = (out.content or "").strip().partition("\n")
        items.append({"id": out.id, "title": out.title or note_title(out.content) or "A note", "meta": _meta(out), "snippet": (out.gist or body.strip())[:180]})
    return answer_layout.cards(f"{len(items)} notes", items)


def layout_for(session: Session, prepared: dict, answer_text: str) -> dict | None:
    """The block this answer carries, or None."""
    if not answer_text:
        return None
    stats = prepared.get("stats")
    if isinstance(stats, dict) and (block := _table(stats)):
        return block
    if str(prepared.get("search_mode") or "").endswith("recent"):
        return _cards(session, answer_text)
    return None


def layout_events(session: Session, prepared: dict, answer_text: str) -> list[dict]:
    """The stream's `panel` event for the block, sent as the turn settles."""
    block = answer_layout.clean(layout_for(session, prepared, answer_text))
    return [answer_layout.event(block)] if block else []
