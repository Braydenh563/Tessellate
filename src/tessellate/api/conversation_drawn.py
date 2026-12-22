"""What an answer drew (a chart, the timeline strips), kept with its saved turn so a reopened chat draws it again (L-chat-380).

Each is rebuilt from its primitives and capped, so nothing else a client sends rides along into the store."""

from __future__ import annotations

import re

#: A card's picture or file is the notebook's own (`ai/composer_items._OWN`), never a remote address.
_OWN = re.compile(r"/(?:media|files)/[^)\s\"'<>\\]{1,500}")
_ITEM_KINDS = {"table", "image", "file", "figure", "checklist"}


def chart_field(chart: dict | None) -> dict:
    """The drawn chart, rebuilt from its primitives so nothing else rides along."""
    rows = chart.get("rows") if isinstance(chart, dict) else None
    if not isinstance(rows, list):
        return {}
    floor = chart.get("floor") is True
    kept = [
        {"label": str(r.get("label", ""))[:200], "value": r["value"], **(_reading(r) if floor else {})}
        for r in rows[:200]
        if isinstance(r, dict)
        and isinstance(r.get("value"), (int, float))
        and not isinstance(r.get("value"), bool)
    ]
    if not kept:
        return {}
    out = {k: str(chart.get(k) or "")[:200] for k in ("title", "kind", "by")}
    about = _kept_number(chart, out["title"]) if floor else {"total": sum(r["value"] for r in kept)}
    return {"chart": {**out, "kind": out["kind"] or "bar", "rows": kept, **about}}


def _kept_number(chart: dict, title: str) -> dict:
    """What the chart of a number the person keeps holds (`ai/kept_numbers_ask.chart`): its readings are no count, so no total."""
    return {"floor": True, "columns": ["When", title], **{k: str(chart.get(k) or "")[:200] for k in ("tick", "series", "source")}}


def _reading(row: dict) -> dict:
    """What a kept number's point holds past its value: as it was written, and a blood pressure's lower number."""
    second = row.get("value2")
    return {"text": str(row.get("text") or "")[:60], **({"value2": second} if isinstance(second, (int, float)) and not isinstance(second, bool) else {})}


def panels_field(panels: list[dict] | None) -> dict:
    """The timeline strips, answer layouts and item cards of the turn, rebuilt from their primitives (a count and a
    label a point; a layout through `answer_layout.clean`, L-chat-633; a card's words and its own-store address)."""
    kept = []
    for panel in (panels or [])[:3]:
        keep = {"layout": _layout, "statistics": _statistics, "items": _items}.get(panel.get("panel"), _timeline)
        kept += keep(panel)
    return {"panels": kept} if kept else {}


def _timeline(panel: dict) -> list[dict]:
    points, labels = panel.get("points"), panel.get("labels")
    if (
        panel.get("panel") != "timeline"
        or not isinstance(points, list)
        or not isinstance(labels, list)
        or not points
    ):
        return []
    nums = [n for n in points[:400] if isinstance(n, (int, float)) and not isinstance(n, bool)]
    if len(nums) != len(points[:400]):
        return []
    return [
        {
            "type": "panel",
            "panel": "timeline",
            "points": nums,
            "labels": [str(x)[:40] for x in labels[:400]],
            **{k: str(panel.get(k) or "")[:80] for k in ("by", "title", "from", "to")},
        }
    ]


def _statistics(_panel: dict) -> list[dict]:
    """The notebook's tiles carry no data of their own: the page reads the live figures when it draws them again (L-chat-638)."""
    return [{"type": "panel", "panel": "statistics"}]


def _layout(panel: dict) -> list[dict]:
    from tessellate.ai import answer_layout

    block = answer_layout.clean(panel.get("layout"))
    return [answer_layout.event(block)] if block else []


def _texts(values: object, cap: int, chars: int = 200) -> list[str]:
    return [str(v)[:chars] for v in values[:cap]] if isinstance(values, list) else []


def _count(value: object) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else 0


def _addresses(item: dict) -> dict:
    """The ids a card opens from: its note, or for a found picture or file (L-chat-655) the Library id."""
    return {k: item[k] for k in ("note_id", "library_id") if _count(item.get(k))}


def _item(item: object) -> dict | None:
    """One card (`ai/composer_items.card`), its words as text and its address only when it is the notebook's own."""
    if not isinstance(item, dict) or item.get("kind") not in _ITEM_KINDS or not (_count(item.get("note_id")) or _count(item.get("library_id"))):
        return None
    out = {k: str(item.get(k) or "")[:200] for k in ("kind", "anchor", "label", "title", "note", "passage", "figure_kind")}
    out.update({k: _count(item.get(k)) for k in ("index", "row_count", "total", "done")})
    out.update(_addresses(item))
    out["head"], out["lines"] = _texts(item.get("head"), 12, 40), _texts(item.get("lines"), 6)
    out["rows"] = [_texts(row, 12, 40) for row in _list(item.get("rows"))[:3]]
    out["checks"] = [{"done": bool(c.get("done")), "text": str(c.get("text") or "")[:200]} for c in _list(item.get("checks"))[:4] if isinstance(c, dict)]
    src = str(item.get("src") or "")
    out["src"] = src if _OWN.fullmatch(src) else ""
    return out


def _list(value: object) -> list:
    return value if isinstance(value, list) else []


def _items(panel: dict) -> list[dict]:
    kept = [card for card in map(_item, _list(panel.get("items"))[:6]) if card]
    return [{"type": "panel", "panel": "items", "items": kept}] if kept else []
