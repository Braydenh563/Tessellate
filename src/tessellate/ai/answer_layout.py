"""**Answer layouts** (L-chat-633, the owner 2026-12-13: "show it to me in a cool ui layout. the ai
should be able to do the same and better in the same cool ui layouts"): the structured block a chat
answer carries under its words, whoever wrote them, drawn by `replyLayoutPanel` (reply-layout.js).

One block is a dict with a `kind` and a `title`::

    {"kind": "tiles",    "title": str, "items": [{"label", "value", "line"?}]}
    {"kind": "table",    "title": str, "columns": [{"key", "label", "align"?}], "rows": [{key: cell, "id"?}]}
    {"kind": "cards",    "title": str, "items": [{"id", "title", "meta"?, "snippet"?}]}
    {"kind": "timeline", "title": str, "items": [{"at": ISO date, "label", "id"?}]}
    {"kind": "record",   "title": str, "fields": [{"label", "value"}], "id"?}
    {"kind": "bars",     "title": str, "lead"?: str, "items": [{"label", "count", "share": 0..1, "meta"?, "group"?, "category"? | "tag"?}]}

A row or item with an integer `id` is a note the layout opens; a bars item with a `category` or a `tag`
opens that one (its share is the fraction of the notebook's notes, so the bar is the count drawn). `align` is "end" for a column of
numbers (the renderer aligns it and sets tabular figures). Every block has a plain-text form
(`plain`): the answer's words stand without it, and a model reads the block as that text.

The stream sends it as a `panel` event (`event`), and the saved turn keeps it through `clean`, which
rebuilds it from its primitives with caps, so nothing else a client sends rides into the store.
"""

from __future__ import annotations

KINDS = ("tiles", "table", "cards", "timeline", "record", "bars")

#: Caps on what one block holds: a page of cards, a screen of rows, a short label.
MAX_ITEMS = 50
MAX_COLUMNS = 8
_TEXT = 300
_LABEL = 120


def event(layout: dict) -> dict:
    """The stream's `panel` event for a block (`renderReplyPanel` draws `panel: "layout"`)."""
    return {"type": "panel", "panel": "layout", "layout": layout}


def tiles(title: str, items: list[dict]) -> dict:
    return {"kind": "tiles", "title": title, "items": items}


def table(title: str, columns: list[dict], rows: list[dict]) -> dict:
    return {"kind": "table", "title": title, "columns": columns, "rows": rows}


def cards(title: str, items: list[dict]) -> dict:
    return {"kind": "cards", "title": title, "items": items}


def timeline(title: str, items: list[dict]) -> dict:
    return {"kind": "timeline", "title": title, "items": items}


def record(title: str, fields: list[dict], note_id: int | None = None) -> dict:
    return {"kind": "record", "title": title, "fields": fields, **({"id": note_id} if note_id is not None else {})}


def bars(title: str, items: list[dict], lead: str = "") -> dict:
    return {"kind": "bars", "title": title, "items": items, **({"lead": lead} if lead else {})}


def _cell(value: object) -> str | int | float:
    if isinstance(value, bool) or value is None:
        return str(value or "")
    return value if isinstance(value, (int, float)) else str(value)[:_TEXT]


def _id(item: dict) -> dict:
    note_id = item.get("id")
    return {"id": note_id} if isinstance(note_id, int) and not isinstance(note_id, bool) else {}


def _text(item: dict, *keys: str, size: int = _TEXT) -> dict:
    return {k: str(item[k])[:size] for k in keys if item.get(k) not in (None, "")}


def _dicts(value: object) -> list[dict]:
    return [v for v in value[:MAX_ITEMS] if isinstance(v, dict)] if isinstance(value, list) else []


def _columns(value: object) -> list[dict]:
    cols = [{**_text(c, "key", "label", size=_LABEL), **({"align": "end"} if c.get("align") == "end" else {})} for c in _dicts(value)[:MAX_COLUMNS]]
    return [c for c in cols if c.get("key")]


def _tiles(layout: dict) -> dict:
    return {"items": [{**_text(i, "label", "line", size=_LABEL), "value": _cell(i.get("value"))} for i in _dicts(layout.get("items")) if i.get("label")]}


def _table(layout: dict) -> dict:
    columns = _columns(layout.get("columns"))
    keys = [c["key"] for c in columns]
    return {"columns": columns, "rows": [{**{k: _cell(r.get(k)) for k in keys}, **_id(r)} for r in _dicts(layout.get("rows"))]}


def _cards(layout: dict) -> dict:
    return {"items": [{**_text(i, "title", "meta", "snippet"), **_id(i)} for i in _dicts(layout.get("items")) if i.get("title")]}


def _timeline(layout: dict) -> dict:
    return {"items": [{**_text(i, "at", "label"), **_id(i)} for i in _dicts(layout.get("items")) if i.get("at") and i.get("label")]}


def _record(layout: dict) -> dict:
    fields = [{**_text(f, "label", size=_LABEL), "value": _cell(f.get("value"))} for f in _dicts(layout.get("fields")) if f.get("label")]
    return {"fields": fields, **_id(layout)}


def _bars(layout: dict) -> dict:
    items = []
    for i in _dicts(layout.get("items")):
        count, share = i.get("count"), i.get("share")
        if not i.get("label") or not isinstance(count, int) or isinstance(count, bool) or not isinstance(share, (int, float)):
            continue
        items.append({**_text(i, "label", "meta", "group", "category", "tag", size=_LABEL), "count": count, "share": round(min(max(float(share), 0.0), 1.0), 4)})
    return {"items": items, **_text(layout, "lead")}


_CLEAN = {"tiles": _tiles, "table": _table, "cards": _cards, "timeline": _timeline, "record": _record, "bars": _bars}


def clean(layout: object) -> dict | None:
    """The block rebuilt from its primitives and capped; None for one that is not a block or is empty."""
    if not isinstance(layout, dict) or layout.get("kind") not in KINDS:
        return None
    kind = str(layout["kind"])
    body = _CLEAN[kind](layout)
    if not any(body.get(k) for k in ("items", "rows", "fields")):
        return None
    return {"kind": kind, "title": str(layout.get("title") or "")[:_LABEL], **body}


def _table_lines(layout: dict) -> list[str]:
    cols = layout.get("columns", [])
    return [" | ".join(c.get("label") or c["key"] for c in cols)] + [" | ".join(str(r.get(c["key"], "")) for c in cols) for r in layout.get("rows", [])]


#: One block as lines of text, a kind each.
_LINES = {
    "tiles": lambda b: [f"{i['label']}: {i['value']}" + (f" ({i['line']})" if i.get("line") else "") for i in b.get("items", [])],
    "table": _table_lines,
    "cards": lambda b: ["- " + i["title"] + (f" ({i['meta']})" if i.get("meta") else "") for i in b.get("items", [])],
    "timeline": lambda b: [f"{i['at']}: {i['label']}" for i in b.get("items", [])],
    "record": lambda b: [f"{f['label']}: {f['value']}" for f in b.get("fields", [])],
    "bars": lambda b: [f"{i['label']}: {i['count']}" + (f" ({i['meta']})" if i.get("meta") else "") for i in b.get("items", [])],
}


def plain(layout: dict) -> str:
    """The block as lines of text: its fallback, and what a model is shown."""
    head = [str(layout["title"])] if layout.get("title") else []
    return "\n".join(head + _LINES.get(str(layout.get("kind")), lambda _b: [])(layout))
