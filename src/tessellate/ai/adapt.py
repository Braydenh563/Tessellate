"""Learn from what I do (once "Adapt to me"): one registry of everything the notebook learned, so a person can see, edit, remove and reset it (L-world-class-2074).

Owner, 2026-12-21: "I want a smart and adapting notebook"; the user must be able to see, edit, add, remove and adjust
everything it learned. Settings, What it learned from you renders whatever is registered here and nothing else, so a new learned
thing appears on that page by registering, with no page code.

**Register a source in one call** (at import, from the module that owns the learning; `ai/adapt_sources.py` is the
worked example)::

    from tessellate.ai import adapt

    adapt.register(
        "word_ranker",                       # id: the route's {source}, stable, lower-case
        "Word ranking",                      # label: the section's title, sentence case
        why="Tuned from the words you picked in search.",   # the default why for each item
        list=lambda session: [{"id": "7", "text": "meeting before standup"}],   # required: dicts id, text, optional why
        edit=lambda session, item_id, text: ...,     # optional: change one item (text is the new words)
        remove=lambda session, item_id: ...,         # optional: forget one item
        reset=lambda session: 3,                     # optional: forget the lot, return how many changed
    )

Every callback gets a SQLAlchemy session and does not commit: the route commits once. `edit`, `remove` and `reset` may
return a callable `undo(session)` that puts things back; the page then offers Undo (and Redo, which repeats the request). A source gives only the
callbacks it can honour; the page shows Edit, Remove and Reset only where one is given. `list` must leave out anything
read from a private note (`learning.unsealed_rows`): private notes never feed learning, so they never show here.

**The switch.** `on()` is the one "Adapt to me" setting (default on). Off, `ignoring()` is true: `learning.record`
writes nothing, and the readers (`learning.corrections`, `boosts`, the dismissals, `memory.persona_with_memory`,
`memory.recalled_for`, held styles) answer as if nothing were learned. What was learned is kept, so switching on again
brings it back. A source that changes behaviour should ask `adapt.ignoring()` at its reader, the same way.
"""

from __future__ import annotations

import logging
import secrets
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

log = logging.getLogger("tessellate.adapt")

#: The preference holding the switch; absent means on.
SWITCH_KEY = "adapt_to_me"


class Unknown(LookupError):
    """No source or item by that id."""


class Unsupported(ValueError):
    """The source does not offer that action."""


@dataclass(frozen=True)
class Source:
    id: str
    label: str
    why: str
    list: Callable[[Session], list[dict[str, Any]]]
    edit: Callable[[Session, str, str], Any] | None = None
    remove: Callable[[Session, str], Any] | None = None
    reset: Callable[[Session], Any] | None = None
    order: int = 100
    add: Callable[[Session, str], Any] | None = None
    adjust: Callable[[Session, str, int], Any] | None = None
    group: str = ""
    choices: tuple[tuple[str, str], ...] = ()


#: id -> source, in registration order (then `order`).
SOURCES: dict[str, Source] = {}


def register(
    id: str,  # noqa: A002
    label: str,
    *,
    why: str,
    list: Callable[[Session], list[dict[str, Any]]],  # noqa: A002
    edit: Callable[[Session, str, str], Any] | None = None,
    remove: Callable[[Session, str], Any] | None = None,
    reset: Callable[[Session], Any] | None = None,
    order: int = 100,
    add: Callable[[Session, str], Any] | None = None,
    adjust: Callable[[Session, str, int], Any] | None = None,
    group: str = "",
    choices: tuple[tuple[str, str], ...] = (),
) -> Source:
    """Add (or replace) a learned source; see the module docstring."""
    SOURCES[id] = Source(id, label, why, list, edit, remove, reset, order, add, adjust, group, choices)
    return SOURCES[id]


def on() -> bool:
    """Is Adapt to me switched on? On when nothing has been set or there is no app state."""
    try:
        from tessellate.core import deps

        if deps._config is None:  # asking must not build the app state (and its data folder)
            return True
        return bool(deps.get_config().get_preference(SWITCH_KEY, True))
    except Exception:  # noqa: BLE001  # no app state: nothing has been switched off
        log.debug("adapt.on: no app state: on", exc_info=True)
        return True


def ignoring() -> bool:
    """True while learning is off: readers answer as if nothing were learned, writers write nothing."""
    return not on()


def set_on(value: bool) -> bool:
    from tessellate.core import deps

    deps.get_config().set_preference(SWITCH_KEY, bool(value))
    return on()


def _source(source_id: str) -> Source:
    found = SOURCES.get(source_id)
    if found is None:
        raise Unknown("That isn't something it learns.")
    return found


def _items(session: Session, src: Source) -> list[dict[str, Any]]:
    try:
        rows = src.list(session)
    except Exception:  # noqa: BLE001  # one broken source never hides the others
        log.warning("adapt source %s could not be listed", src.id, exc_info=True)
        return []
    return [
        {"id": str(r["id"]), "text": str(r.get("text") or ""), "why": str(r.get("why") or src.why)}
        #: `more` and `less` are what each way of adjusting this item is called; absent, it can't go that way.
        | {k: str(r[k]) for k in ("more", "less") if r.get(k) and src.adjust}
        for r in rows
    ]


def overview(session: Session) -> dict[str, Any]:
    """The whole page: the switch and every source with its items."""
    ordered = sorted(SOURCES.values(), key=lambda s: s.order)
    return {
        "on": on(),
        "sources": [
            {
                "id": s.id,
                "label": s.label,
                "why": s.why,
                "items": _items(session, s),
                "can_edit": s.edit is not None,
                "can_remove": s.remove is not None,
                "can_reset": s.reset is not None,
                "can_add": s.add is not None,
                "choices": [{"value": v, "label": label} for v, label in s.choices],
                "group": s.group,
            }
            for s in ordered
        ],
    }


#: token -> undo callable, newest last: Undo is for this run of the app (the page's own undo stack is too).
def quiet(call: Callable, *args: Any, otherwise: Any = None) -> Any:
    """Run one learning call; whatever goes wrong in it never fails the action that fed it (`otherwise` stands in)."""
    try:
        return call(*args)
    except Exception:  # noqa: BLE001  # a full disk or a broken store file must not cost a save
        log.debug("adapt: %s failed", getattr(call, "__name__", call), exc_info=True)
        return otherwise


_UNDO: OrderedDict[str, Callable[[Session], None]] = OrderedDict()
_UNDO_KEEP = 50


def keep_undo(undo: Any) -> str | None:
    if not callable(undo):
        return None
    #: Random, never built from the undo itself: a token whose undo was dropped must not come round again for another.
    token = secrets.token_urlsafe(16)
    _UNDO[token] = undo
    while len(_UNDO) > _UNDO_KEEP:
        _UNDO.popitem(last=False)
    return token


def undo(session: Session, token: str) -> None:
    """Run (once) the undo a source handed back."""
    fn = _UNDO.pop(token, None)
    if fn is None:
        raise Unknown("That can't be undone any more.")
    fn(session)


def edit(session: Session, source_id: str, item_id: str, text: str) -> str | None:
    src = _source(source_id)
    if src.edit is None:
        raise Unsupported("That can't be edited, only removed.")
    return keep_undo(src.edit(session, item_id, text))


def remove(session: Session, source_id: str, item_id: str) -> str | None:
    src = _source(source_id)
    if src.remove is None:
        raise Unsupported("That can't be removed one at a time.")
    return keep_undo(src.remove(session, item_id))


def add(session: Session, source_id: str, text: str) -> str | None:
    src = _source(source_id)
    if src.add is None:
        raise Unsupported("Nothing can be added here.")
    return keep_undo(src.add(session, text))


def adjust(session: Session, source_id: str, item_id: str, step: int) -> str | None:
    """One step more (1) or less (-1)."""
    src = _source(source_id)
    if src.adjust is None:
        raise Unsupported("That can't be turned up or down.")
    return keep_undo(src.adjust(session, item_id, step))


def reset_group(session: Session, group: str) -> tuple[int, str | None]:
    """Reset every source in a group, with one Undo for the lot."""
    ids = [s.id for s in SOURCES.values() if group and s.group == group and s.reset is not None]
    if not ids:
        raise Unknown("That isn't something it learns.")
    changed, undos = 0, []
    for source_id in ids:
        got = SOURCES[source_id].reset(session)
        count, back = got if isinstance(got, tuple) else (got, None)
        changed += int(count or 0)
        if callable(back):
            undos.append(back)

    def undo_all(s: Session) -> None:
        for back in undos:
            back(s)

    return changed, keep_undo(undo_all)


def reset(session: Session, source_id: str) -> tuple[int, str | None]:
    """(how many changed, an undo token). A source's `reset` returns the count, or `(count, undo)`."""
    src = _source(source_id)
    if src.reset is None:
        raise Unsupported("That can't be reset.")
    got = src.reset(session)
    if isinstance(got, tuple):
        return int(got[0] or 0), keep_undo(got[1])
    return int(got or 0), None
