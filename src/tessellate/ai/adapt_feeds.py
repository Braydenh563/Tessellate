"""Feeds the four learned stores from what the person does, and lists them on Settings, What it learned from you
(L-general-2321; the shared shape for the other stores: `_store_source`).

Each hook is called from a route or writer and never raises: learning must not fail a save.
The stores only get kinds, category and tag names and clock readings, never note text.
"""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from tessellate.ai import adapt, adapt_pacing
from tessellate.ai import adapt_store as store
from tessellate.core import deps
from tessellate.core.config import user_now

#: A correction kind's prefix -> what it says about that kind of suggestion.
_DECISIONS = {"accept_": "accept", "confirm_": "accept", "dismiss_": "dismiss"}


def _dir() -> Path:
    return Path(deps.get_config().data_dir)


def _now() -> datetime:
    return user_now(deps.get_config())


def _decided(correction_kind: str, subject: dict) -> tuple[str, str] | None:
    """(kind, action) an accept, confirm or dismiss correction says; None for any other.
    "Done" on a plan is not a no to the suggestion."""
    if subject.get("reason") == "done":
        return None
    for prefix, action in _DECISIONS.items():
        if correction_kind.startswith(prefix):
            return correction_kind[len(prefix) :], action
    return None


def decision(correction_kind: str, subject: dict, ref: int) -> None:
    """A correction that accepts or dismisses a suggestion paces its kind. `ref` is the correction's id."""
    said = _decided(correction_kind, subject)
    if said:
        adapt.quiet(lambda: adapt_pacing.record(_dir(), *said, _now(), ref=ref))


def undone(correction_kind: str, subject: dict, ref: int) -> None:
    """That correction was undone: take back its own pacing event, and no other (a private one left none)."""
    said = _decided(correction_kind, subject)
    if said:
        adapt.quiet(lambda: adapt_pacing.forget(_dir(), *said, ref=ref))


def tags(taken: int, dismissed: int, restored: int, private: bool = False) -> None:
    """A note's suggested tags were answered; a restored one takes its dismissal back. A private note's
    answers taught nothing, so a restore there takes nothing back either."""
    if private:
        return
    for action, times in (("accept", taken), ("dismiss", dismissed)):
        for _ in range(times):
            adapt.quiet(lambda: adapt_pacing.record(_dir(), "tag", action, _now()))
    for _ in range(restored):
        adapt.quiet(lambda: adapt_pacing.forget(_dir(), "tag", "dismiss"))


def pace(kind: str, action: str) -> str | None:
    """The person pressed "More of this" or "Less of this" on a suggestion: the token that takes this press back,
    or None when it taught nothing (Adapt to me is off)."""
    kept: list[bool] = []

    def press() -> None:
        kept.append(adapt_pacing.record(_dir(), kind, action, _now()))

    undo = adapt.quiet(lambda: store.undoable_file(_dir(), adapt_pacing.NAME, adapt_pacing.EMPTY, press))
    return adapt.keep_undo(undo) if undo and kept[0] else None


def limit(kind: str, most: int) -> int:
    """How many of `kind` to show at once: `most` at the learned pace (never under one)."""
    rate = adapt.quiet(lambda: adapt_pacing.rate(_dir(), kind, _now()))
    return most if rate is None else max(1, round(most * rate))


def quiet() -> bool:
    """Is this a quiet hour? The unprompted surfaces offer nothing then."""
    return bool(adapt.quiet(lambda: adapt_pacing.is_quiet(_dir(), _now())))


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


def _hours(text: str) -> list[int]:
    """"Quiet hours: 22:00, 23" -> [22, 23]; "none" or nothing -> []."""
    label, colon, hours = text.partition(":")
    said = hours if colon and label.strip().lower() == "quiet hours" else text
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
