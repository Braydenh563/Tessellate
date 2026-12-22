"""Feeds the four learned stores from what the person does, and lists them on Settings, Adapt to me
(L-general-2321; the shared shape for the other stores: `_store_source`).

Each hook is called from a route or writer and never raises: learning must not fail a save.
The stores only get kinds, category and tag names and clock readings, never note text.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from tessellate.ai import adapt, adapt_pacing
from tessellate.ai import adapt_store as store
from tessellate.core import deps
from tessellate.core.config import user_now

log = logging.getLogger("tessellate.adapt")

#: A correction kind's prefix -> what it says about that kind of suggestion.
_DECISIONS = {"accept_": "accept", "confirm_": "accept", "dismiss_": "dismiss"}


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


def _decided(correction_kind: str, subject: dict) -> tuple[str, str] | None:
    """(kind, action) an accept, confirm or dismiss correction says; None for any other.
    "Done" on a plan is not a no to the suggestion."""
    if subject.get("reason") == "done":
        return None
    for prefix, action in _DECISIONS.items():
        if correction_kind.startswith(prefix):
            return correction_kind[len(prefix) :], action
    return None


def decision(correction_kind: str, subject: dict) -> None:
    """A correction that accepts or dismisses a suggestion paces its kind."""
    said = _decided(correction_kind, subject)
    if said:
        _safe(lambda: adapt_pacing.record(_dir(), *said, _now()))


def undone(correction_kind: str, subject: dict) -> None:
    """That correction was undone: take its pacing event back."""
    said = _decided(correction_kind, subject)
    if said:
        _safe(lambda: adapt_pacing.forget(_dir(), *said))


def tags(taken: int, dismissed: int, restored: int, private: bool = False) -> None:
    """A note's suggested tags were answered; a restored one takes its dismissal back."""
    for _ in range(taken):
        _safe(lambda: adapt_pacing.record(_dir(), "tag", "accept", _now(), private))
    for _ in range(dismissed):
        _safe(lambda: adapt_pacing.record(_dir(), "tag", "dismiss", _now(), private))
    for _ in range(restored):
        _safe(lambda: adapt_pacing.forget(_dir(), "tag", "dismiss"))


def pace(kind: str, action: str) -> bool:
    """The person pressed "More of this" or "Less of this" on a suggestion."""
    return bool(_safe(lambda: adapt_pacing.record(_dir(), kind, action, _now())))


def limit(kind: str, most: int) -> int:
    """How many of `kind` to show at once: `most` at the learned pace (never under one)."""
    rate = _safe(lambda: adapt_pacing.rate(_dir(), kind, _now()))
    return most if rate is None else max(1, round(most * rate))


def quiet() -> bool:
    """Is this a quiet hour? The unprompted surfaces offer nothing then."""
    return bool(_safe(lambda: adapt_pacing.is_quiet(_dir(), _now())))


# --- the registry ---------------------------------------------------------------------


def _undo_of(name: str):  # noqa: ANN202
    """A callable that puts one store's file back as it is now."""
    before = store.read(_dir(), name, None)

    def undo(_session) -> None:  # noqa: ANN001
        if before is None:
            store.wipe(_dir(), name)
        else:
            store.write(_dir(), name, before)

    return undo


def _rows(items: list[dict]) -> list[dict]:
    return [{"id": r["id"], "text": f"{r['label']}: {r['value']}", "why": r["why"]} for r in items]


def _store_source(module, listed, remove, edit=None):  # noqa: ANN001, ANN202
    def removed(_session, item_id: str):  # noqa: ANN001, ANN202
        undo = _undo_of(module.NAME)
        remove(item_id)
        return undo

    def reset(_session):  # noqa: ANN001, ANN202
        count, undo = len(listed()), _undo_of(module.NAME)
        module.reset(_dir())
        return count, undo

    def edited(_session, item_id: str, text: str):  # noqa: ANN001, ANN202
        undo = _undo_of(module.NAME)
        edit(item_id, text.strip())
        return undo

    return {"list": lambda _session: _rows(listed()), "remove": removed, "reset": reset, "edit": edited if edit else None}


def _number(text: str) -> float:
    try:
        return float(text.rsplit(":", 1)[-1])
    except ValueError as exc:
        raise adapt.Unsupported("Give a number.") from exc


def _hours(text: str) -> list[int]:
    """"Quiet hours: 22:00, 23" -> [22, 23]; "none" or nothing -> []."""
    said = re.sub(r"^\s*quiet hours\s*:", "", text, flags=re.IGNORECASE).strip()
    words = [w for w in re.split(r"[,\s]+", said) if w and w.lower() != "none"]
    found = [re.fullmatch(r"([01]?\d|2[0-3])(?::00)?", w) for w in words]
    if not all(found):
        raise adapt.Unsupported("Give hours from 0 to 23, such as 22, 23, or none.")
    return [int(m.group(1)) for m in found]


def _edit_pacing(item_id: str, text: str) -> None:
    """Quiet hours are a list of hours, every other row a pace; each has its own writer."""
    if item_id == adapt_pacing.QUIET:
        adapt_pacing.set_quiet(_dir(), _hours(text))
    else:
        adapt_pacing.edit(_dir(), item_id, _number(text), _now())


adapt.register("pacing", "Suggestion pacing", why="Your accepts and dismisses.", order=60, **_store_source(
    adapt_pacing, lambda: adapt_pacing.list_items(_dir(), _now()), lambda i: adapt_pacing.remove(_dir(), i),
    _edit_pacing))
