"""What a map's node stands for, between two computers (LEDGER L-general-5405).

A node of a map points at a note, a document, a file or a saved link by its number, and the numbers differ on the two
computers. It crosses with the name both know the thing by (its sid). One that is not here yet, or never comes (it is
private there, or its file comes at the next sync), is kept by that name (`ref_sid`) and points at nothing, never at
whatever has the number here; `find_waiting` points it once the thing is in.
"""

from __future__ import annotations

import json
from typing import Any, Callable

from sqlalchemy import Text, or_, select, type_coerce, update
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import set_committed_value

from tessellate.core.database import Attachment, Bookmark, Document, Entry, WhiteboardObject

#: What the node calls the kind, what `sync_extras.Names` calls it, and its rows. A note goes by its own sid.
KINDS = {"document": ("document", Document), "file": ("file", Attachment), "link": ("bookmark", Bookmark)}
ALL = ("note", *KINDS)


def loads(text: object) -> dict:
    try:
        found = json.loads(text) if isinstance(text, str) else None
    except ValueError:
        return {}
    return found if isinstance(found, dict) else {}


def _number(data: dict) -> int | None:
    ref = data.get("ref_id")
    return ref if isinstance(ref, int) and not isinstance(ref, bool) else None


def told(shapes: list[tuple[str, str]], names: Any) -> tuple[dict[str, str], dict[str, str]]:
    """(notes, other things) the nodes of a map stand for, by number and by `kind|number`: each one's sid. One that is
    gone here has the sid it had. A private map answers a pass with its nodes sealed (no key is held): then every thing
    of that kind that came from another computer is named, for its number here is not the number in its name."""
    notes, things = {}, {}
    for kind in {kind for kind, text in shapes if kind in ALL and not loads(text)}:
        came = names.came("entry" if kind == "note" else KINDS[kind][0])
        (notes if kind == "note" else things).update({str(i) if kind == "note" else f"{kind}|{i}": sid for i, sid in came.items()})
    for kind, text in shapes:
        ref = _number(loads(text)) if kind in ALL else None
        if ref is not None and kind == "note":
            notes[str(ref)] = names.note(ref) or f"{names.device}:{ref}"
        elif ref is not None:
            things[f"{kind}|{ref}"] = names.of(KINDS[kind][0], ref)
    return notes, things


def sid_in(kind: object, data: dict, state: dict) -> str | None:
    """The sid of what the node stands for, as `state` names it."""
    ref = _number(data)
    if ref is None:
        return data["ref_sid"] if isinstance(data.get("ref_sid"), str) else None
    held = state.get("things") if kind in KINDS else state.get("refs")
    return (held if isinstance(held, dict) else {}).get(f"{kind}|{ref}" if kind in KINDS else str(ref))


def portable(row: dict, state: dict) -> dict:
    """The node as both computers have it: by sid, pointing here already or not."""
    data = loads(row.get("data"))
    if _number(data) is None and not isinstance(data.get("ref_sid"), str):
        return row
    kept = {k: v for k, v in data.items() if k != "ref_sid"}
    return {**row, "data": json.dumps({**kept, "ref_id": sid_in(row.get("kind"), data, state)}, sort_keys=True)}


def _pointed(data: dict, sid: str, here: int | None) -> str:
    kept = {k: v for k, v in data.items() if k not in ("ref_id", "ref_sid")}
    return json.dumps({**kept, **({"ref_sid": sid} if here is None else {"ref_id": here})})


def finder(session: Session, names: Any, note_id: Callable[[object], int | None]) -> Callable[[str, str], int | None]:
    """(kind, sid) to the number here, None while it is not here."""
    def local(kind: str, sid: str) -> int | None:
        if kind == "note":
            return note_id(sid)
        said, model = KINDS[kind]
        found = names.local(said, sid)
        return found if found is not None and session.get(model, found) is not None else None

    return local


def put(rows: list[dict], state: dict, peer: str, local: Callable[[str, str], int | None]) -> list[dict]:
    """The other computer's nodes with this notebook's numbers. A number it gave no name for is a thing of its own."""
    out = []
    for row in rows:
        data, kind = loads(row.get("data")), row.get("kind")
        sid = sid_in(kind, data, state) or (f"{peer}:{data['ref_id']}" if _number(data) is not None else None)
        out.append({**row, "data": _pointed(data, sid, local(kind, sid))} if kind in ALL and sid else row)
    return out


def find_waiting(session: Session, local: Callable[[str, str], int | None], around: Callable[[Entry], Any]) -> None:
    """Points the nodes whose thing is here now. No change of the person's: the times stay, and `around` (a context for
    the map) keeps it out of what was changed here."""
    shut = select(Entry.id).where(Entry.is_board.is_(True), Entry.is_private.is_(True))
    waiting = session.scalars(select(WhiteboardObject).where(WhiteboardObject.kind.in_(ALL), or_(
        type_coerce(WhiteboardObject.data, Text).contains('"ref_sid"'), WhiteboardObject.board_id.in_(shut)))).all()
    found: dict[int, list[tuple[WhiteboardObject, str]]] = {}
    for row in waiting:
        data = loads(row.data)
        here = local(row.kind, data["ref_sid"]) if isinstance(data.get("ref_sid"), str) else None
        if here is not None:
            found.setdefault(row.board_id, []).append((row, _pointed(data, "", here)))
    for board_id, rows in found.items():
        board = session.get(Entry, board_id)
        if board is None:
            continue
        with around(board):
            for row, data in rows:
                was, row.data = row.updated_at, data
                session.flush()
                session.execute(update(WhiteboardObject.__table__).where(WhiteboardObject.__table__.c.id == row.id).values(updated_at=was))
                set_committed_value(row, "updated_at", was)
    session.commit()
