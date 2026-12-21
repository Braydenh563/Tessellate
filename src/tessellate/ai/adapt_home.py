"""Home adapts: dashboard widget order and the default tab follow use (L-general-2323).

The frontend reports a widget or tab opened; the order is the decayed count.
A pinned or moved widget locks its place and use never moves it.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from tessellate.ai import adapt_store as store

NAME = "home"


def _data(data_dir: Path) -> dict:
    return store.read(data_dir, NAME, {"uses": [], "locked": {}})


def record_use(data_dir: Path, kind: str, name: str, now: datetime) -> bool:
    """`kind` is "widget" or "tab"."""
    if kind not in ("widget", "tab") or not store.is_on(data_dir):
        return False
    data = _data(data_dir)
    data["uses"].append({"kind": kind, "name": name, "at": now.isoformat()})
    data["uses"] = data["uses"][-1000:]
    store.write(data_dir, NAME, data)
    return True


def _scores(data: dict, kind: str, now: datetime) -> dict[str, float]:
    out: dict[str, float] = {}
    for u in data["uses"]:
        if u["kind"] == kind:
            out[u["name"]] = out.get(u["name"], 0.0) + store.decay(1.0, u["at"], now)
    return out


def widget_order(data_dir: Path, current: list[str], now: datetime) -> list[str]:
    """`current` reordered by use; locked widgets keep their index, ties keep `current` order."""
    if not store.is_on(data_dir):
        return list(current)
    data = _data(data_dir)
    scores = _scores(data, "widget", now)
    locked = {n: i for n, i in data["locked"].items() if n in current}
    free = sorted(
        (n for n in current if n not in locked),
        key=lambda n: (-scores.get(n, 0.0), current.index(n)),
    )
    out: list[str | None] = [None] * len(current)
    for name, idx in sorted(locked.items(), key=lambda p: p[1]):
        out[min(idx, len(out) - 1)] = out[min(idx, len(out) - 1)] or name
    placed = {n for n in out if n}
    it = iter(n for n in free + [n for n in locked if n not in placed])
    return [n or next(it) for n in out]


def default_tab(data_dir: Path, now: datetime, tabs: list[str], fallback: str) -> str:
    """The most-used tab once one has clearly led (3 decayed uses and twice the runner-up)."""
    if not store.is_on(data_dir):
        return fallback
    scores = {k: v for k, v in _scores(_data(data_dir), "tab", now).items() if k in tabs}
    ranked = sorted(scores.values(), reverse=True)
    if not ranked or ranked[0] < 3 or (len(ranked) > 1 and ranked[0] < 2 * ranked[1]):
        return fallback
    return max(scores, key=scores.get)


def lock(data_dir: Path, name: str, index: int) -> None:
    """The person pinned or moved `name` to `index`: use no longer moves it."""
    data = _data(data_dir)
    data["locked"][name] = int(index)
    store.write(data_dir, NAME, data)


def unlock(data_dir: Path, name: str) -> None:
    data = _data(data_dir)
    data["locked"].pop(name, None)
    store.write(data_dir, NAME, data)


def list_items(
    data_dir: Path, now: datetime, widgets: list[str], tabs: list[str], fallback: str
) -> list[dict]:
    rows = [
        {
            "id": f"widget:{n}",
            "label": f"Widget {n}",
            "value": i,
            "why": "Placed by how often you open it.",
        }
        for i, n in enumerate(widget_order(data_dir, widgets, now))
    ]
    tab = default_tab(data_dir, now, tabs, fallback)
    rows.append(
        {"id": "tab", "label": "Default tab", "value": tab, "why": "The tab you open most."}
    )
    for n, i in _data(data_dir)["locked"].items():
        rows.append(
            {
                "id": f"lock:{n}",
                "label": f"{n} stays put",
                "value": i,
                "why": "You moved or pinned it.",
            }
        )
    return rows


def edit(data_dir: Path, item_id: str, value: str | int) -> None:
    """Edit a row: a widget's place (locks it) or the default tab (pins it with a lasting count)."""
    kind, _, name = item_id.partition(":")
    if kind in ("widget", "lock"):
        lock(data_dir, name, int(value))


def remove(data_dir: Path, item_id: str) -> None:
    kind, _, name = item_id.partition(":")
    data = _data(data_dir)
    if kind == "lock":
        data["locked"].pop(name, None)
    elif kind == "tab":
        data["uses"] = [u for u in data["uses"] if u["kind"] != "tab"]
    else:
        data["uses"] = [
            u for u in data["uses"] if not (u["kind"] == "widget" and u["name"] == name)
        ]
    store.write(data_dir, NAME, data)


def reset(data_dir: Path) -> None:
    store.wipe(data_dir, NAME)
