"""What you changed, newest first, and each change put back: the Undo that is still there after a restart.

The page's own undo stack is the page's (`frontend/js/status.js`): a reload, a lock or a quit ends it, and the event
log had every value it needed all along. `POST /events/undo` stays for the AI's changes, a span at a time. This is one
change at a time, by the person who made it, from a list where they can see it.

**The rule for putting back is one comparison:** the note must still be as the change left it. Then nothing written
since can be lost, whoever wrote it, and undoing the put-back is the same call on the event it wrote.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import timedelta
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from tessellate.core.database import Category, Entry
from tessellate.core.database_models_more import AuditLog
from tessellate.core.events import _UNDOABLE_ENTRY_FIELDS, ACTOR_USER, _readable_now, _write_fields, acting_as, changed, entry_state, is_compacted, record

#: One change: saves of one note as it is typed, and one act over many notes (a move to the bin, an import).
SAME_EDIT = timedelta(minutes=10)
SAME_ACT = timedelta(seconds=10)
#: How far back one page reads. An import of a few thousand notes is one row.
READ_AT_MOST = 12_000
#: The first words that differ, before and after, so an edit is recognised without opening it.
CLIP = 90

_BINNED = ("deleted", "binned")


def _put_back_already(session: Session) -> set[int]:
    """The events a put-back reversed, less those whose put-back was itself undone."""
    gone: set[int] = set()
    rows = session.execute(select(AuditLog.id, AuditLog.payload).where(AuditLog.action == "restored").order_by(AuditLog.id.desc()).limit(READ_AT_MOST))
    for row_id, payload in rows:
        if row_id not in gone and isinstance(payload, dict):
            gone.update(i for i in payload.get("undid") or [] if isinstance(i, int))
    return gone


def _groups(session: Session) -> Iterator[list]:
    """Your events as acts, newest first; the rows of each newest first too."""
    from tessellate.repo import content

    skip = _put_back_already(session)
    query = select(AuditLog.id, AuditLog.action, AuditLog.entity_type, AuditLog.entity_id, AuditLog.created_at).where(
        or_(AuditLog.actor == ACTOR_USER, AuditLog.actor.is_(None)),
        AuditLog.entity_id.is_not(None),
        or_(AuditLog.entity_type == "entry", AuditLog.action.in_(_BINNED) & AuditLog.entity_type.in_(list(content.KINDS))),
        AuditLog.action.not_in(("revised", "dated", "purged", "redone", "imported")),
    )
    group: list = []
    for row in session.execute(query.order_by(AuditLog.id.desc()).limit(READ_AT_MOST)):
        if row.id in skip:
            continue
        if group:
            last = group[-1]
            same = (last.action, last.entity_type) == (row.action, row.entity_type)
            apart = last.created_at - row.created_at
            one_note = last.entity_id == row.entity_id
            if same and (apart <= SAME_EDIT if one_note else apart <= SAME_ACT and row.action != "edited" and not _twice(group, row)):
                group.append(row)
                continue
            yield group
        group = [row]
    if group:
        yield group


def _twice(group: list, row) -> bool:  # noqa: ANN001
    """A group is either many saves of one note or one act on each of many, never a mix."""
    return len(group) > 1 and group[0].entity_id == group[1].entity_id


def _open_notes(session: Session, ids: list[int]) -> dict[int, Entry]:
    """The notes this list may name: a private one, or one in a private space, keeps its own History and is not here."""
    from tessellate.entry import private_space

    found: dict[int, Entry] = {}
    for at in range(0, len(ids), 500):
        for entry in session.scalars(select(Entry).where(Entry.id.in_(ids[at : at + 500]), Entry.is_private.is_(False))):
            if not private_space.is_private_space(session, entry.workspace_id):
                found[entry.id] = entry
    return found


def _state(session: Session, entry: Entry) -> dict[str, Any]:
    from tessellate.entry import memberships

    return entry_state(entry) | {"also_in": memberships.entry_also_ids(session, entry.id)}


def _span(rows: list[AuditLog]) -> tuple[dict, dict]:
    """The values before the first of one note's events (oldest first), and after the last."""
    before: dict[str, Any] = {}
    after: dict[str, Any] = {}
    for row in rows:
        payload = row.payload if isinstance(row.payload, dict) and not is_compacted(row) else {}
        if row.action == "created":
            before, after = {"is_deleted": True}, {"is_deleted": False}
            continue
        for key, value in (payload.get("before") or {}).items():
            before.setdefault(key, value)
        after.update(payload.get("after") or {})
    keys = [key for key in after if key in before and key in _UNDOABLE_ENTRY_FIELDS and before[key] != after[key]]
    return {key: before[key] for key in keys}, {key: after[key] for key in keys}


def _target(session: Session, entry: Entry, rows: list[AuditLog]) -> tuple[str, dict, dict]:
    """`(status, values to put back, values the change made)`; status is "back" when it can be done."""
    before, after = _span(rows)
    if not before:
        return "nothing kept", {}, {}
    now = _state(session, entry)
    if any(now.get(key) != value for key, value in after.items() if key != "deleted_at"):
        return "changed since", before, after
    if "content" in before and not _readable_now(before["content"]):
        return "nothing kept", {}, {}
    if before.get("category_id") and session.get(Category, before["category_id"]) is None:
        return "category gone", before, after
    if before.get("is_deleted") and not before.get("deleted_at"):
        from tessellate.core.database import utcnow

        before["deleted_at"] = utcnow().isoformat()
    return "back", before, after


def _first_difference(before: str, after: str) -> tuple[str, str]:
    was, now = before.splitlines(), after.splitlines()
    at = next((i for i, pair in enumerate(zip(was, now)) if pair[0] != pair[1]), min(len(was), len(now)))
    # A line added or taken out whole: the rest of the text only moved.
    if was[at:] and now[at:] and len(was) != len(now):
        more, less = (now, was) if len(now) > len(was) else (was, now)
        if less[at] in more[at:]:
            return ("", _clip(now[at:])) if more is now else (_clip(was[at:]), "")
    return _clip(was[at:]), _clip(now[at:])


def _clip(lines: list[str]) -> str:
    text = next((line.strip() for line in lines if line.strip()), "")
    return text if len(text) <= CLIP else text[: CLIP - 1].rstrip() + "…"


def _rows(session: Session, ids: list[int]) -> list[AuditLog]:
    return [row for at in range(0, len(ids), 500) for row in session.scalars(select(AuditLog).where(AuditLog.id.in_(ids[at : at + 500])).order_by(AuditLog.id))]


def _note_change(session: Session, group: list) -> dict[str, Any] | None:
    from tessellate.entry.text import display_title

    ids = sorted({row.entity_id for row in group})
    action = group[0].action
    # One note written is a note, not a change to take back; many at once were one act.
    if action == "created" and len(ids) == 1:
        return None
    notes = _open_notes(session, ids)
    if not notes:
        return None
    said: dict[str, Any] = {}
    if len(ids) == 1:
        entry = notes[ids[0]]
        status, before, after = _target(session, entry, _rows(session, [row.id for row in group]))
        if status == "nothing kept":
            return None
        said = {"status": status, "fields": sorted(set(after) - {"deleted_at"}), "gone": bool(entry.is_deleted), "name": display_title(entry.content)}
        if "content" in after:
            said["was"], said["now"] = _first_difference(before["content"] or "", after["content"] or "")
    else:
        here = [row for row in group if row.entity_id in notes]
        binned = {"created": False, "deleted": True, "restored": False}.get(action)
        left = [row for row in here if binned is None or bool(notes[row.entity_id].is_deleted) is binned]
        group = left
        if not left:
            return None
        said = {"status": "back", "fields": [], "gone": False, "name": display_title(notes[left[0].entity_id].content), "count": len({r.entity_id for r in left})}
    return {"kind": "entry", "action": action, "events": [row.id for row in group], "entity_id": ids[0], "at": group[0].created_at, "count": 1} | said


def _binned_thing(session: Session, group: list) -> dict[str, Any] | None:
    """A document, a reminder, a saved link and the rest: their move to the bin, while they are still in it."""
    from tessellate.entry import private_space
    from tessellate.repo import content

    row = group[0]
    adapter = content.KINDS[row.entity_type]
    thing = adapter.find_any(session, row.entity_id)
    if thing is None or not adapter.is_binned(session, thing):
        return None
    if getattr(thing, "is_private", False) or private_space.is_private_space(session, getattr(thing, "workspace_id", None)):
        return None
    name = next((str(value) for key in ("title", "name", "text", "original_name", "url") if (value := getattr(thing, key, None))), "")
    return {"kind": row.entity_type, "action": "deleted", "events": [row.id], "entity_id": row.entity_id, "at": row.created_at, "count": 1,
            "status": "back", "fields": [], "gone": True, "name": name}


def mine(session: Session, limit: int = 60) -> dict[str, Any]:
    """The newest changes of yours that this notebook can still put back, or say why not."""
    items: list[dict[str, Any]] = []
    for group in _groups(session):
        if group[0].entity_type == "entry":
            item = _note_change(session, group)
            if item:
                items.append(item)
        else:
            items += filter(None, (_binned_thing(session, [row]) for row in group))
        if len(items) >= limit:
            break
    return {"items": items[:limit]}


def put_back(session: Session, ids: list[int]) -> dict[str, Any]:
    """Reverse these events of one change. Notes changed since are left and counted; never commits. `restored`
    names the events it wrote: the same call on those takes the put-back back."""
    from tessellate.repo import content

    by_thing: dict[tuple[str, int], list[AuditLog]] = {}
    for row in _rows(session, ids):
        by_thing.setdefault((row.entity_type, row.entity_id), []).append(row)
    notes = _open_notes(session, [entity_id for kind, entity_id in by_thing if kind == "entry"])
    restored: list[int] = []
    touched: list[int] = []
    left = 0
    for (kind, entity_id), rows in by_thing.items():
        if kind != "entry":
            if kind in content.KINDS and all(row.action in _BINNED for row in rows) and content.restore(session, kind, entity_id)[1]:
                touched.append(entity_id)
            else:
                left += 1
            continue
        entry = notes.get(entity_id)
        status, target, _ = _target(session, entry, rows) if entry is not None else ("gone", {}, {})
        if status != "back":
            left += 1
            continue
        was = _state(session, entry)
        _write_fields(session, entry, target)
        with acting_as(ACTOR_USER):
            wrote = record(session, "restored", "entry", entity_id, detail="put back",
                           payload={**changed(was, _state(session, entry)), "undid": [row.id for row in rows]})
        session.flush()
        touched.append(entity_id)
        if wrote is not None:
            restored.append(wrote.id)
    return {"put_back": len(touched), "left": left, "ids": touched, "restored": restored}
