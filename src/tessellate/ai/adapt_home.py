"""Home adapts: dashboard widget order and the default tab follow use (L-general-2323).

The frontend reports a widget or tab opened; the order is the decayed count.
A pinned or moved widget locks its place and use never moves it.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from tessellate.ai import adapt
from tessellate.ai import adapt_store as store
from tessellate.core import clock

NAME = "home"
#: Decayed opens before use moves anything: once or twice is not a habit.
HABIT = 3
EMPTY: dict = {"uses": []}


def _data(data_dir: Path) -> dict:
    return store.read(data_dir, NAME, {"uses": []})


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


def widget_order(data_dir: Path, current: list[str], now: datetime, locked: list[str] | None = None) -> list[str]:
    """`current` reordered by use; a `locked` widget keeps its place, ties keep `current` order."""
    if not store.is_on(data_dir):
        return list(current)
    scores = {n: s for n, s in _scores(_data(data_dir), "widget", now).items() if s >= HABIT - 0.01}
    held = {n: i for i, n in enumerate(current) if n in set(locked or [])}
    free = sorted((n for n in current if n not in held), key=lambda n: (-scores.get(n, 0.0), current.index(n)))
    return _hold(free, held, len(current))


def _hold(free: list[str], locked: dict[str, int], size: int) -> list[str]:
    """`free` with each locked name put back at its index (two on one index: the next place)."""
    out = list(free)
    for name, index in sorted(locked.items(), key=lambda p: (p[1], p[0])):
        out.insert(min(index, size - 1), name)
    return out


def default_tab(data_dir: Path, now: datetime, tabs: list[str], fallback: str | None) -> str | None:
    """The most-used tab once one has clearly led (3 decayed uses and twice the runner-up)."""
    if not store.is_on(data_dir):
        return fallback
    scores = {k: v for k, v in _scores(_data(data_dir), "tab", now).items() if k in tabs}
    ranked = sorted(scores.values(), reverse=True)
    if not ranked or ranked[0] < HABIT - 0.01 or (len(ranked) > 1 and ranked[0] < 2 * ranked[1]):
        return fallback
    return max(scores, key=scores.get)


def list_items(data_dir: Path, now: datetime, locked: list[str] | None = None) -> list[dict]:
    """What use has taught: the habits, the starting tab and the places held."""
    data, held = _data(data_dir), list(locked or [])

    def words(name: str) -> str:
        return name.replace("-", " ").replace("_", " ")

    rows = [
        {"id": f"widget:{n}", "text": f"Home shows the {words(n)} widget earlier", "why": "You use it often."}
        for n, s in sorted(_scores(data, "widget", now).items(), key=lambda p: (-p[1], p[0]))
        if s >= HABIT - 0.01 and n not in held
    ]
    tab = default_tab(data_dir, now, sorted(_scores(data, "tab", now)), None)
    if tab and tab != "dashboard":
        rows.append({"id": "tab", "text": f"Opens on {words(tab).capitalize()}", "why": "The tab you open most."})
    rows.extend(
        {"id": f"lock:{n}", "text": f"The {words(n)} widget stays where it is", "why": "You moved it."} for n in sorted(held)
    )
    return rows


def remove(data_dir: Path, item_id: str) -> None:
    """Forget the uses behind a row (`tab`, or `widget:<name>`)."""
    kind, _, name = item_id.partition(":")
    data = _data(data_dir)
    if kind == "tab":
        data["uses"] = [u for u in data["uses"] if u["kind"] != "tab"]
    else:
        data["uses"] = [u for u in data["uses"] if not (u["kind"] == "widget" and u["name"] == name)]
    store.write(data_dir, NAME, data)


def edit(data_dir: Path, item_id: str, value: str) -> None:
    """Nothing here is typed over: a place is changed by moving the card on the page."""


def reset(data_dir: Path) -> None:
    store.wipe(data_dir, NAME)


def record_features(data_dir: Path, features: list[str], now: datetime) -> None:
    """The usage ledger's `home:widget:<name>` and `home:tab:<name>` presses (routes_usage)."""
    for feature in features:
        parts = feature.split(":")
        if len(parts) == 3 and parts[0] == "home":
            record_use(data_dir, parts[1], parts[2], now)


def _config():  # noqa: ANN202
    from tessellate.core import deps

    return deps.get_config()


def _dir() -> Path:
    return Path(_config().data_dir)


def _layout() -> dict:
    return dict(_config().get_preference("dashboard_layout", {}) or {})


def _locked() -> list[str]:
    return list(_layout().get("locked") or [])


def _set_locked(names: list[str]) -> None:
    _config().set_preference("dashboard_layout", {**_layout(), "locked": names})


def _held_change(names: list[str]) -> object:
    """Set which widgets are held in place; hands back the undo of that alone (the page moves others meanwhile)."""
    return store.undoable(f"{_dir()}:held", _locked, _set_locked, lambda: _set_locked(names))


def _list_source(session: object) -> list[dict]:
    return list_items(_dir(), clock.wall(), _locked())


def _remove_source(session: object, item_id: str) -> object:
    kind, _, name = item_id.partition(":")
    if kind == "lock":
        return _held_change([n for n in _locked() if n != name])
    return store.undoable_file(_dir(), NAME, EMPTY, lambda: remove(_dir(), item_id))


def _reset_source(session: object) -> tuple[int, object]:
    count = len(_list_source(session))
    undos = [store.undoable_file(_dir(), NAME, EMPTY, lambda: reset(_dir()))]
    if _locked():
        undos.append(_held_change([]))

    def undo(s: object) -> None:
        for back in undos:
            back(s)

    return count, undo


adapt.register(
    NAME, "Home", why="From what you open.", list=_list_source, remove=_remove_source, reset=_reset_source, order=60
)
