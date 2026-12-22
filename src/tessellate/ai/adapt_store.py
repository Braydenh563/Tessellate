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
