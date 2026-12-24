"""Shared base of the learned stores behind "Adapt to me" (L-general-2321..2323, L-chat-2238).

Each store is one small JSON file in `<data dir>/adapt/`, so it is visible
(the Settings registry lists it), editable, removable and resettable, and
works with the model off. Nothing here reads a note: a caller passes only a
kind, a category, a tag or a clock reading, and a private note is refused at
`allow()` so it can never feed a store.

The global switch is Settings' "Adapt to me" (`adapt.on`), plus a per-folder file; every `record_*` in the four
store modules returns without writing while it is off.
"""

from __future__ import annotations

import json
import math
import os
from collections import Counter
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from tessellate.ai import adapt

#: A signal is worth half after this many days (the same span as learning.HALF_LIFE_DAYS).
HALF_LIFE_DAYS = 30.0


def folder(data_dir: Path | str) -> Path:
    return Path(data_dir) / "adapt"


def read(data_dir: Path | str, name: str, default: Any) -> Any:
    try:
        return json.loads((folder(data_dir) / f"{name}.json").read_text("utf-8"))
    except (OSError, ValueError):
        return default


def write(data_dir: Path | str, name: str, value: Any) -> None:
    root = folder(data_dir)
    root.mkdir(parents=True, exist_ok=True)
    target = root / f"{name}.json"
    temp = target.with_suffix(".tmp")
    temp.write_text(json.dumps(value, indent=1, sort_keys=True), "utf-8")
    os.replace(temp, target)


def wipe(data_dir: Path | str, name: str) -> None:
    (folder(data_dir) / f"{name}.json").unlink(missing_ok=True)


def is_on(data_dir: Path | str) -> bool:
    """The global "Adapt to me" switch; on until the person turns it off."""
    return adapt.on() and bool(read(data_dir, "switch", {}).get("on", True))


def set_on(data_dir: Path | str, on: bool) -> None:
    write(data_dir, "switch", {"on": bool(on)})


def allow(data_dir: Path | str, private: bool = False) -> bool:
    """May a signal be written? Not while the switch is off, never from a private note."""
    return is_on(data_dir) and not private


def decay(weight: float, then: str, now: datetime) -> float:
    """`weight` after the days between ISO stamp `then` and `now`."""
    try:
        days = max(0.0, (now - datetime.fromisoformat(then)).total_seconds() / 86400)
    except (TypeError, ValueError):
        return weight
    return weight * math.pow(0.5, days / HALF_LIFE_DAYS)


# --- undo -----------------------------------------------------------------------------

_GONE: Any = object()
#: Changes kept per place, as many as `adapt.keep_undo` keeps undos.
_KEEP = 50
#: Per place, the changes made there as `[before, after]`, oldest first.
_CHANGES: dict[str, list[list]] = {}


def _reverse_rows(before: list, after: list, now: list) -> list:
    """The rows the change added are taken out, the ones it took out are put back (by `at`, when they have one)."""
    marks = {id(r): json.dumps(r, sort_keys=True) for r in (*before, *after, *now)}
    was, came = Counter(marks[id(r)] for r in before), Counter(marks[id(r)] for r in after)
    added, lost = came - was, was - came
    out = []
    for row in now:
        if added[marks[id(row)]] > 0:
            added[marks[id(row)]] -= 1
        else:
            out.append(row)
    for row in before:
        if lost[marks[id(row)]] > 0:
            lost[marks[id(row)]] -= 1
            out.append(row)
    if all(isinstance(r, dict) and "at" in r for r in out):
        out.sort(key=lambda r: r["at"])
    return out


def reverse(before: Any, after: Any, now: Any) -> Any:
    """`now` with the change from `before` to `after` taken back, and every other change kept.

    A dict goes key by key, a list row by row, a number by its difference; any other value goes back only
    while it is still what the change made it.
    """
    if before == after:
        return now
    if now == after:
        return before
    sides = (before, after, now)
    for kind, turn in ((dict, _reverse_keys), (list, _reverse_rows), ((int, float), _reverse_sum)):
        if all(v is _GONE or (isinstance(v, kind) and not isinstance(v, bool)) for v in sides):
            blank = kind() if isinstance(kind, type) else 0
            return turn(*(blank if v is _GONE else v for v in sides))
    return now


def _reverse_keys(before: dict, after: dict, now: dict) -> dict:
    now = dict(now)
    for key in {**before, **after}:
        value = reverse(before.get(key, _GONE), after.get(key, _GONE), now.get(key, _GONE))
        if value is _GONE:
            now.pop(key, None)
        else:
            now[key] = value
    return now


def _reverse_sum(before: float, after: float, now: float) -> Any:
    return round(now + before - after, 6) or _GONE


def undoable(place: str, read_now: Callable[[], Any], put: Callable[[Any], None], change: Callable[[], Any]) -> Callable:
    """Run `change` and hand back the undo of that change alone.

    `place` names the one thing `read_now` and `put` read and write. The later changes there are rewritten
    as if the undone one had never been made, so undoing two in either order ends where both began.
    """
    step = [read_now(), None]
    change()
    step[1] = read_now()
    steps = _CHANGES.setdefault(place, [])
    steps.append(step)
    del steps[:-_KEEP]

    def undo(_session: object = None) -> None:
        put(reverse(*step, read_now()))
        at = next((i for i, s in enumerate(steps) if s is step), None)
        later = steps if at is None else steps[at + 1 :]
        for other in later:
            other[:] = [reverse(*step, value) for value in other]
        if at is not None:
            del steps[at]

    return undo


def undoable_file(data_dir: Path | str, name: str, empty: dict, change: Callable[[], Any]) -> Callable:
    """`undoable` over one store's file; `empty` is what the store reads when it has none."""

    def put(value: dict) -> None:
        if value == empty:
            wipe(data_dir, name)
        else:
            write(data_dir, name, value)

    return undoable(f"{folder(data_dir)}/{name}", lambda: {**empty, **read(data_dir, name, {})}, put, change)
