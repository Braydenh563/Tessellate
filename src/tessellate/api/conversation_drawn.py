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
    """The timeline strips of the turn, rebuilt from their primitives (a count and a label a point)."""
    kept = []
    for panel in (panels or [])[:3]:
        points, labels = panel.get("points"), panel.get("labels")
        if (
            panel.get("panel") != "timeline"
            or not isinstance(points, list)
            or not isinstance(labels, list)
            or not points
        ):
            continue
        nums = [n for n in points[:400] if isinstance(n, (int, float)) and not isinstance(n, bool)]
        if len(nums) != len(points[:400]):
            continue
        kept.append(
            {
                "type": "panel",
                "panel": "timeline",
                "points": nums,
                "labels": [str(x)[:40] for x in labels[:400]],
                **{k: str(panel.get(k) or "")[:80] for k in ("by", "title", "from", "to")},
            }
        )
    return {"panels": kept} if kept else {}
