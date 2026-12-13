"""What an answer drew (a chart, the timeline strips), kept with its saved turn so a reopened chat draws it again (L-chat-380).

Each is rebuilt from its primitives and capped, so nothing else a client sends rides along into the store."""

from __future__ import annotations


def chart_field(chart: dict | None) -> dict:
    """The drawn chart, rebuilt from its primitives so nothing else rides along."""
    rows = chart.get("rows") if isinstance(chart, dict) else None
    if not isinstance(rows, list):
        return {}
    kept = [
        {"label": str(r.get("label", ""))[:200], "value": r["value"]}
        for r in rows[:200]
        if isinstance(r, dict)
        and isinstance(r.get("value"), (int, float))
        and not isinstance(r.get("value"), bool)
    ]
    if not kept:
        return {}
    out = {k: str(chart.get(k) or "")[:200] for k in ("title", "kind", "by")}
    return {
        "chart": {
            **out,
            "kind": out["kind"] or "bar",
            "rows": kept,
            "total": sum(r["value"] for r in kept),
        }
    }


def panels_field(panels: list[dict] | None) -> dict:
    """The timeline strips and answer layouts of the turn, rebuilt from their primitives (a count and a
    label a point; a layout through `answer_layout.clean`, L-chat-633)."""
    kept = []
    for panel in (panels or [])[:3]:
        keep = {"layout": _layout, "statistics": _statistics}.get(panel.get("panel"), _timeline)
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
