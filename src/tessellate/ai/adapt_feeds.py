"""Feeds the four learned stores from what the person does, and lists them on Settings, Adapt to me
(L-general-2321; the shared shape for the other stores: `_store_source`).

Each hook is called from a route or writer and never raises: learning must not fail a save.
The stores only get kinds, category and tag names and clock readings, never note text.
"""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from typing import Any

from tessellate.ai import adapt, adapt_pacing
from tessellate.ai import adapt_store as store
from tessellate.core import deps
from tessellate.core.config import user_now

log = logging.getLogger("tessellate.adapt")

#: Correction kind -> the suggestion kind it is a decision about.
_DECISIONS = {"accept_": "accept", "dismiss_": "dismiss"}


def _dir() -> Path:
    return Path(deps.get_config().data_dir)


def _now() -> datetime:
    return user_now(deps.get_config())


def _safe(call, *args: Any) -> Any:  # noqa: ANN001
    try:
        return call(*args)
    except Exception:  # noqa: BLE001  # learning never fails the action that fed it
        log.debug("adapt feed %s failed", getattr(call, "__name__", call), exc_info=True)
        return None


def decision(correction_kind: str) -> None:
    """An accept_* or dismiss_* correction paces that kind of suggestion."""
    for prefix, action in _DECISIONS.items():
        if correction_kind.startswith(prefix):
            _safe(lambda: adapt_pacing.record(_dir(), correction_kind[len(prefix):], action, _now()))


def pace(kind: str, action: str) -> bool:
    """The person pressed "More of this" or "Less of this" on a suggestion."""
    return bool(_safe(lambda: adapt_pacing.record(_dir(), kind, action, _now())))


def limit(kind: str, most: int) -> int:
    """How many of `kind` to show at once, at the learned pace (never under one)."""
    rate = _safe(lambda: adapt_pacing.rate(_dir(), kind, _now()))
    return most if rate is None or rate >= 1 else max(1, round(most * rate))


# --- the registry ---------------------------------------------------------------------


def _rows(items: list[dict]) -> list[dict]:
    return [{"id": r["id"], "text": f"{r['label']}: {r['value']}", "why": r["why"]} for r in items]


def _store_source(module, listed, remove, edit=None):  # noqa: ANN001, ANN202
    def changed(change):  # noqa: ANN001, ANN202
        return store.undoable_file(_dir(), module.NAME, module.EMPTY, change)

    def removed(_session, item_id: str):  # noqa: ANN001, ANN202
        return changed(lambda: remove(item_id))

    def reset(_session):  # noqa: ANN001, ANN202
        return len(listed()), changed(lambda: module.reset(_dir()))

    def edited(_session, item_id: str, text: str):  # noqa: ANN001, ANN202
        return changed(lambda: edit(item_id, text.strip()))

    return {"list": lambda _session: _rows(listed()), "remove": removed, "reset": reset, "edit": edited if edit else None}


def _number(text: str) -> float:
    try:
        return float(text.rsplit(":", 1)[-1])
    except ValueError as exc:
        raise adapt.Unsupported("Give a number.") from exc


adapt.register("pacing", "Suggestion pacing", why="Your accepts and dismisses.", order=60, **_store_source(
    adapt_pacing, lambda: adapt_pacing.list_items(_dir(), _now()), lambda i: adapt_pacing.remove(_dir(), i),
    lambda i, t: adapt_pacing.edit(_dir(), i, _number(t), _now())))
