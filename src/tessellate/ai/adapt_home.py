"""Home adapts: dashboard widget order and the default tab follow use (L-general-2323).

The frontend reports a widget or tab opened; the order is the decayed count.
A pinned or moved widget locks its place and use never moves it.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from tessellate.ai import adapt
from tessellate.ai import adapt_store as store

NAME = "home"
#: Decayed opens before use moves anything: once or twice is not a habit.
HABIT = 3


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
    scores = {n: s for n, s in _scores(data, "widget", now).items() if s >= HABIT - 0.01}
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


def default_tab(data_dir: Path, now: datetime, tabs: list[str], fallback: str | None) -> str | None:
    """The most-used tab once one has clearly led (3 decayed uses and twice the runner-up)."""
    if not store.is_on(data_dir):
        return fallback
    scores = {k: v for k, v in _scores(_data(data_dir), "tab", now).items() if k in tabs}
    ranked = sorted(scores.values(), reverse=True)
    if not ranked or ranked[0] < HABIT - 0.01 or (len(ranked) > 1 and ranked[0] < 2 * ranked[1]):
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


def list_items(data_dir: Path, now: datetime, tabs: list[str] | None = None) -> list[dict]:
    """What use has taught: the habits, the starting tab and the places held."""
    data = _data(data_dir)
    words = lambda n: n.replace("-", " ").replace("_", " ")  # noqa: E731
    rows = [
        {"id": f"widget:{n}", "text": f"Home shows the {words(n)} widget earlier", "why": "You use it often."}
        for n, s in sorted(_scores(data, "widget", now).items(), key=lambda p: (-p[1], p[0]))
        if s >= HABIT - 0.01 and n not in data["locked"]
    ]
    used = tabs or sorted(_scores(data, "tab", now))
    tab = default_tab(data_dir, now, used, None)
    if tab and tab != "dashboard":
        rows.append({"id": "tab", "text": f"Opens on {words(tab).capitalize()}", "why": "The tab you open most."})
    rows.extend(
        {"id": f"lock:{n}", "text": f"The {words(n)} widget stays where it is", "why": "You moved it."}
        for n in sorted(data["locked"])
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


def unlock_all(data_dir: Path) -> None:
    data = _data(data_dir)
    if data["locked"]:
        data["locked"] = {}
        store.write(data_dir, NAME, data)


def _dir() -> Path:
    from tessellate.core import deps

    return Path(deps.get_config().data_dir)


def _undoable(change) -> object:  # noqa: ANN001
    """Run `change(data_dir)` and hand back what puts the file as it was."""
    data_dir = _dir()
    before = _data(data_dir)
    change(data_dir)
    return lambda session: store.write(data_dir, NAME, before)


def _reset_source(session: object) -> tuple[int, object]:
    count = len(list_items(_dir(), datetime.now()))
    return count, _undoable(reset)


adapt.register(
    NAME,
    "Home",
    why="From what you open.",
    list=lambda session: list_items(_dir(), datetime.now()),
    remove=lambda session, item_id: _undoable(lambda d: remove(d, item_id)),
    reset=_reset_source,
    order=60,
)
