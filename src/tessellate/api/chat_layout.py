"""Which answer layout a chat answer carries (L-chat-633; the shape is `ai/answer_layout.py`).

Read from what the turn already computed, never from the words a model wrote, so the block is the
same with the model on or off (CHAT_PLAN decision 75: it assists the answer, it never replaces it):

- a counted answer whose rows each name a note ("my longest notes") is a **table**, note and figure;
- the newest notes ("show me the last 12 notes I wrote") are **cards**, in the answer's order;
- a records answer said as a list (`composer_query.published`, the `result` on its answer event) is
  cards when its rows are notes in the default columns, else a table of its columns. One already
  said as a table, or by groups, is a markdown table in the words, so it carries no second one.

The Statistics tiles stay `reply_panel`'s ("statistics"), which reads the live page.
"""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from tessellate.ai import answer_layout

_NOTE_LINK = re.compile(r"#/notes/(\d+)")
_MD_TABLE = re.compile(r"^\|.*\|\s*$", re.M)
#: The columns a note card says itself (title, date, category, words, tags): rows of these are cards.
_CARD_COLUMNS = {"date", "title", "category", "words", "tags"}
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
    return _cards_of(session, [int(n) for n in _NOTE_LINK.findall(answer_text or "")])


def _cards_of(session: Session, note_ids: list[int]) -> dict | None:
    from tessellate.ai.study import title_of  # composer_frame.note_title's reader, outside the composer boundary
    from tessellate.api.entry_out import to_out_bulk  # avoids a route-module cycle
    from tessellate.repo import notes as notes_repo

    ids = list(dict.fromkeys(note_ids))[: answer_layout.MAX_ITEMS]
    entries = [e for e in (notes_repo.find(session, i) for i in ids) if e is not None and not e.is_deleted and not e.is_private]
    if len(entries) < _AT_LEAST:
        return None
    items = []
    for out in to_out_bulk(session, entries):
        _, _, body = (out.content or "").strip().partition("\n")
        items.append({"id": out.id, "title": out.title or title_of(out.content).rstrip(":").rstrip() or "A note", "meta": _meta(out), "snippet": (out.gist or body.strip())[:180]})
    return answer_layout.cards(f"{len(items)} notes", items)


def _result(prepared: dict) -> tuple[dict, str] | None:
    for event in prepared.get("early_events") or []:
        if isinstance(event, dict) and isinstance(event.get("result"), dict):
            return event["result"], str(event.get("delta") or "")
    return None


def _records(session: Session, result: dict, said: str) -> dict | None:
    rows = [r for r in result.get("rows") or [] if isinstance(r, dict)]
    columns = [c for c in result.get("columns") or [] if isinstance(c, dict) and c.get("key")]
    if len(rows) < _AT_LEAST or result.get("groups") or _MD_TABLE.search(said):
        return None
    if ids := _card_ids(result, columns, rows):
        return _cards_of(session, ids)
    return _records_table(result, columns, rows)


def _card_ids(result: dict, columns: list[dict], rows: list[dict]) -> list[int]:
    """The rows' note ids when every row is a note said in a card's own columns, else none."""
    ids = [r["_note"] for r in rows if isinstance(r.get("_note"), int)]
    cardable = result.get("table") == "notes" and len(ids) == len(rows) and {c["key"] for c in columns} <= _CARD_COLUMNS
    return ids if cardable else []


def _records_table(result: dict, columns: list[dict], rows: list[dict]) -> dict:
    cols = [{"key": c["key"], "label": str(c.get("header") or c["key"]), **({"align": "end"} if c.get("type") == "number" else {})} for c in columns]
    noun = result.get("noun") or ["row", "rows"]
    return answer_layout.table(f"{len(rows)} {noun[-1]}", cols, [{**{c["key"]: r.get(c["key"]) for c in cols}, **_row_id(r)} for r in rows])


def _row_id(row: dict) -> dict:
    return {"id": row["_note"]} if isinstance(row.get("_note"), int) else {}


def layout_for(session: Session, prepared: dict, answer_text: str) -> dict | None:
    """The block this answer carries, or None."""
    if not answer_text:
        return None
    if found := _result(prepared):
        return _records(session, *found)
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
