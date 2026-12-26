"""Where everything is, across a sync (L-general-3190): a move to another space, which no note or document says itself.

An item that arrives brings its space's name and lands there (`import_spaces.sent` and `land`). This goes beside the
manifest, as the links do: every item outside the default space, and when it was moved. The later move stands; with no
move on record, what an older version put in the default space goes to its own. A move changes no item's time, so it
never decides whose words stand.

Nothing in a private space is listed, and nothing here is moved into one or out of one.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core import vault
from tessellate.core.database import Document, Entry, Space, impersonate_workspace
from tessellate.core.database_models_more import AuditLog
from tessellate.entry import import_spaces, moving
from tessellate.entry.import_spaces import HOME
from tessellate.entry.sync_facts import iso, storable, utc, when
from tessellate.entry.sync_segments import (
    DAMAGED,
    KEY_PREFIX,
    SID,
    SegmentError,
    _hold_time,
    digest,
)

FORMAT = 1
_MODELS = {"entry": Entry, "document": Document}
#: Items moved per commit: a pull cut off part way keeps what it had.
BATCH = 200
_NEVER = datetime.min.replace(tzinfo=timezone.utc)


def moved_at(session: Session) -> dict[tuple[str, int], datetime]:
    """When each item was last moved to another space, from the log (`moving.log_placed`)."""
    out = {}
    for payload, logged in session.execute(select(AuditLog.payload, AuditLog.created_at).where(
            AuditLog.entity_type == "entry", AuditLog.action == "moved", AuditLog.entity_id.is_(None)).order_by(AuditLog.id)):
        payload = payload if isinstance(payload, dict) else {}
        at = when(payload["at"]) if "at" in payload else utc(logged)
        for kind, ids in (payload.get("placed") or {}).items():
            out.update({(kind, i): at for i in ids if at is not None})
    return out


class _Here:
    """Every item that may be named to another computer: its sid, where it is, and when it was put there."""

    def __init__(self, session: Session, names: Any) -> None:
        self.at = moved_at(session)
        self.private = set(session.scalars(select(Space.id).where(Space.is_private.is_(True))))
        self.rows: dict[tuple[str, str], tuple[int, str, bool]] = {}
        for kind, model in _MODELS.items():
            key = Entry.client_key if model is Entry else Document.id
            for i, space, sealed, key in session.execute(select(model.id, model.workspace_id, model.is_private, key)
                                                         .where(model.sealed_by_space.is_(False)).order_by(model.id)):
                if space not in self.private:
                    came = isinstance(key, str) and key.startswith(KEY_PREFIX)
                    sid = key[len(KEY_PREFIX):] if came else names.of(kind, i)
                    self.rows[kind, sid] = (i, space or HOME, bool(sealed))


def _version(space: str, at: datetime | None) -> str:
    return f"{space}@{iso(at)}"


def export(session: Session, names: Any, folder: bool = False, had: dict[str, list[str]] | None = None) -> dict[str, Any]:
    """The items outside the default space or moved back to it, and those spaces' names. `folder`: no private item.
    `had`: where each was on another computer when this one took it from there, so that one knows its own move."""
    with impersonate_workspace(session, ""):
        here = _Here(session, names)
        items = [{"kind": kind, "sid": sid, "space": space, "at": iso(here.at.get((kind, i))),
                  "had": (had or {}).get(f"{kind}|{sid}", [])}
                 for (kind, sid), (i, space, sealed) in here.rows.items()
                 if (space != HOME or (kind, i) in here.at) and not (folder and sealed)]
        body = {"items": items, "names": {space: import_spaces.sent(session, space).get("space_named")
                                          for space in sorted({x["space"] for x in items} - {HOME})}}
    return {"format": FORMAT, **body, "digest": digest([body])}


def _checked(answer: object) -> dict | None:
    """The other computer's list; None from an older version, which sends none."""
    if answer is None:
        return None
    if not isinstance(answer, dict) or answer.get("format") != FORMAT:
        raise SegmentError(DAMAGED)
    body = {k: answer.get(k) for k in ("items", "names")}
    whole = isinstance(body["items"], list) and isinstance(body["names"], dict)
    if not whole or answer.get("digest") != digest([body]):
        raise SegmentError(DAMAGED)
    #: One not in order is left out and said (L-general-5502). An item that is not listed stays in its space.
    items = [x for x in body["items"] if _line(x)]
    return {"items": items, "names": {k: v for k, v in body["names"].items() if storable([k, v])}, "damaged": len(body["items"]) - len(items)}


def _line(x: object) -> bool:
    return (isinstance(x, dict) and storable(x) and all(isinstance(x.get(k), str) for k in ("kind", "sid", "space")) and x["kind"] in _MODELS
            and isinstance(x.get("at"), str | None) and isinstance(x.get("had", []), list) and bool(SID.fullmatch(x["sid"])))


def pull(session: Session, names: Any, answer: object, base: dict[str, list[str]] | None = None) -> tuple[int, int]:
    """Everything the other computer moved since this one, moved here; how many, and how many lines were left out. In the caller's `acting_as` and every
    space. `base` is [their place then, ours] for each item after the last sync, and is brought up to date: a move back
    on a computer whose clock is behind counts (L-general-3384); the clocks settle only what moved on both."""
    body, base = _checked(answer), {} if base is None else base
    if body is None:
        return 0, 0
    taken: dict[tuple[str, str], tuple[str, str | None]] = {}
    here, locked = _Here(session, names), vault.key() is None
    moves: dict[tuple[str, str | None], dict[str, list[int]]] = defaultdict(lambda: {"entry": [], "document": []})
    for line in body["items"]:
        held = here.rows.get((line["kind"], line["sid"]))
        if held is None or (held[2] and locked):  # not here, or its files and reminders cannot be read: at the next sync
            continue
        at, mine = when(line.get("at")), here.at.get((line["kind"], held[0]))
        key, theirs, ours = f"{line['kind']}|{line['sid']}", _version(line["space"], at), _version(held[1], mine)
        was = base.get(key)
        if was is not None and was[0] == theirs:
            continue  # moved only here since
        if _is_lost(names, line, held[1], at, mine) or _moves(_only_there(line, was, ours), at, mine):
            moves[line["space"], line.get("at")][line["kind"]].append(held[0])
            taken[line["kind"], line["sid"]] = (theirs, iso(at))
        else:
            base[key] = [theirs, ours, "ours"] if at != mine else [theirs, ours]
    moved = sum(_move(session, {"space": space, "space_named": body["names"].get(space)}, at, ids)
                for (space, at), ids in moves.items())
    if taken:
        _agree(_Here(session, names), taken, base)
    return moved, body["damaged"]


def _agree(now: _Here, taken: dict[tuple[str, str], tuple[str, str | None]], base: dict[str, list[str]]) -> None:
    """What was moved here is where both have it from now on."""
    for item, (theirs, at) in taken.items():
        found = now.rows.get(item)
        moved_here = found is not None and (found[1] != HOME or theirs.startswith(f"{HOME}@"))
        if moved_here and iso(now.at.get((item[0], found[0]))) == at:  # else its space is private here: tried again
            base[f"{item[0]}|{item[1]}"] = [theirs, _version(found[1], when(at))]


def _only_there(line: dict, was: list[str] | None, ours: str) -> bool:
    return (was is not None and was[1:] == [ours]) or ours in line.get("had", [])


def _moves(only_there: bool, at: Any, mine: Any) -> bool:
    return at != mine and (only_there or (at or _NEVER) > (mine or _NEVER))


def _is_lost(names: Any, line: dict, space: str, at: Any, mine: Any) -> bool:
    """An older version put it in the default space, and neither side ever moved it."""
    return space == HOME and at is None and mine is None and not line["sid"].startswith(f"{names.device}:")


def _move(session: Session, item: dict, at: str | None, ids: dict[str, list[int]]) -> int:
    found = import_spaces.here(session, item)
    if found is not None and found.is_private:
        return 0
    space, moved = import_spaces.land(session, item), 0
    for kind, model in _MODELS.items():
        for start in range(0, len(ids[kind]), BATCH):
            rows = list(session.scalars(select(model).where(model.id.in_(ids[kind][start:start + BATCH]))))
            away = [row for row in rows if (row.workspace_id or HOME) != space]
            held = [(row, row.updated_at) for row in away]
            if model is Entry:
                moving._move_entries(session, away, space)  # noqa: SLF001  # the move the app itself makes
                moving._move_dependents(session, [row.id for row in away], space)  # noqa: SLF001
            for row, time in held:
                row.workspace_id = space
                _hold_time(session, row, time)
            # Said for one already there too: the move's time is what the next comparison goes by.
            moving.log_placed(session, f"{len(rows)} item(s) to the space {space}, from the other computer", at,
                              **{kind: [row.id for row in rows]})
            moved += len(away)
            session.commit()
    return moved
