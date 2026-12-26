"""Documents, boards and attached files between paired computers (WORLD_CLASS_PLAN B6, decision 13).

Notes travel by the audit log (decision 1). These three do not all reach it
(a document's edit, a card moved on a board, a drawing removed), so they
travel by state: after the notes, the puller reads the other computer's
manifest, one line per item with a hash of its portable state (every id
that differs between the two computers replaced by a sid), and fetches only
the items whose hash differs from its own copy's. Applying them is
`sync_extras_apply.py`.

A private document or board ships its sealed columns as the ciphertext they
hold (read past the column type, which answers a pass with the locked
placeholder) and is opened with both keys on the other side, as a private
note is (decision 12). Its hash is its time and its row counts, since the
two computers' ciphertexts of the same words differ. An item a private space
seals is listed with an empty hash: it exists, and it stays home. So is a
private note's file whose bytes are sealed; its name says what it is about, so
where the bytes may still go (sealed at the next unlock) the name goes as stored.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Iterator

from sqlalchemy import Text, select, type_coerce
from sqlalchemy.orm import Session

from tessellate.core import file_hash, sealed_files, sync_state
from tessellate.core.database import (
    Attachment,
    Bookmark,
    Document,
    DocumentLink,
    Entry,
    WhiteboardNode,
    WhiteboardObject,
    WhiteboardSketch,
    impersonate_workspace,
)
from tessellate.core.database_base import note_private
from tessellate.entry import (
    export_folder,
    import_spaces,
    private_board,
    private_space,
    sync_bytes,
    sync_facts,
    sync_kinds,
    sync_links,
    sync_refs,
    sync_rows,
    sync_spaces,
)
from tessellate.entry.bin import including_binned
from tessellate.entry.rows import _iso, _row
from tessellate.entry.sync_segments import KEY_PREFIX, note_sid

FORMAT = 1
#: Items per `items` answer; the puller asks in turns.
MAX_ITEMS = 50
KINDS = ("document", "board", "file")
#: The kinds of row the list has only the hashes of (`sync_rows`).
_WHOLE = {kind.name: kind for kind in sync_kinds.KINDS if kind.heavy}
#: Everything `items` answers for.
ASKABLE = (*KINDS, *_WHOLE, "bytes")
#: A board's rows, in the order the export folder writes them.
CANVAS = (("nodes", WhiteboardNode), ("sketches", WhiteboardSketch), ("objects", WhiteboardObject))
#: The columns a private board seals (as `database._SEALED_COLUMNS` has them).
SEALED = {Document: ("title", "content", "threads"), WhiteboardSketch: ("data",), WhiteboardObject: ("data",),
          WhiteboardNode: ("comments",),  # a card's thread (L-whiteboard-204)
          Attachment: ("filename",)}
_ROW_LEFT_OUT = {"workspace_id", "board_id", "created_at"}


#: The manifest hash of a document or board the folder withdraws (INBOX 1783): it matches no real hash.
WITHHELD = "withheld"


def withheld(state: dict) -> dict[str, Any]:
    """A document or board made private, or moved into a private space, after it went out in the clear: its name and
    the times only."""
    return {"kind": state["kind"], "sid": state["sid"], "is_private": True, "withheld": True,
            "updated_at": state["updated_at"], "privacy_at": state.get("privacy_at")}


def iso(value: Any) -> str | None:
    return _iso(value) if value is not None else None  # one date format for both


def digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


class Names:
    """This notebook's sids: an item that came from another computer keeps the sid it came with."""

    def __init__(self, session: Session, device: str, landed: dict[str, dict[str, list]], data_dir: Path | None = None) -> None:
        self.session, self.device, self.data_dir = session, device, data_dir
        #: Of a kind `sync_rows` carries every landing is known here: no later row takes a freed id of one (`PermanentIds`).
        self.arrived = {kind: {sid: local for sid, (local, stamp) in rows.items()
                               if kind not in KINDS or _still(session, kind, local, stamp)}
                        for kind, rows in landed.items()}
        self._back = {kind: {i: s for s, i in rows.items()} for kind, rows in self.arrived.items()}

    def of(self, kind: str, local_id: int) -> str:
        return self._back.get(kind, {}).get(local_id) or f"{self.device}:{local_id}"

    def landed(self, kind: str, sid: str, local_id: int) -> None:
        """One came in just now: what is read next may hang on it."""
        self.arrived.setdefault(kind, {})[sid] = local_id
        self._back.setdefault(kind, {})[local_id] = sid

    def came(self, kind: str) -> dict[int, str]:
        """Every item of the kind that came from another computer: its number here, and its sid."""
        if kind != "entry":
            return self._back.get(kind, {})
        rows = self.session.execute(select(Entry.id, Entry.client_key).where(Entry.client_key.startswith(KEY_PREFIX, autoescape=True)))
        return {i: key[len(KEY_PREFIX):] for i, key in rows}

    def note(self, entry_id: int | None) -> str | None:
        entry = self.session.get(Entry, entry_id) if entry_id is not None else None
        return note_sid(entry, self.device) if entry is not None else None

    def local(self, kind: str, sid: str) -> int | None:
        """The local id of `sid`, if it is here."""
        found = self.arrived.get(kind, {}).get(sid)  # one of this computer's own too, once it came back from another
        return sync_facts.own_id(sid, self.device) if found is None else found


def mark(row: Document | Attachment | Bookmark) -> str:
    """What tells a row that came from another computer from a later one given its freed id."""
    if isinstance(row, Bookmark):
        return sync_facts.iso(row.created_at) or ""  # as `sync_rows` marks one
    return row.stored_name if isinstance(row, Attachment) else iso(row.created_at) or ""


def _still(session: Session, kind: str, local: int, stamp: str) -> bool:
    row = session.get({"file": Attachment, "bookmark": Bookmark}.get(kind, Document), local)
    return row is not None and (not stamp or mark(row) == stamp)


def raw(session: Session, model: type, row_id: int) -> dict[str, str]:
    """A private row's sealed columns as stored: ciphertext, whoever is asking."""
    columns = [type_coerce(getattr(model, name), Text).label(name) for name in SEALED[model]]
    found = session.execute(select(*columns).where(model.id == row_id)).one()
    return {name: found._mapping[name] or "" for name in SEALED[model]}


def document_state(session: Session, doc: Document, names: Names) -> dict[str, Any]:
    words = raw(session, Document, doc.id) if doc.is_private else {
        "title": doc.title, "content": doc.content, "threads": doc.threads or ""}
    linked = session.scalars(select(DocumentLink.entry_id).where(DocumentLink.document_id == doc.id))
    state = {"kind": "document", "sid": names.of("document", doc.id), **words, "file_type": doc.file_type,
             **import_spaces.sent(session, doc.workspace_id), "is_private": bool(doc.is_private),
             "archived_at": iso(doc.archived_at), "deleted_at": iso(doc.deleted_at),
             "notes": sorted({s for s in map(names.note, linked) if s}), "updated_at": iso(doc.updated_at) or "",
             #: The day it was made goes with it, so the other computer never says it was made the day it arrived
             #: (the owner, 2026-12-13). Out of `item_hash`, as every created_at is.
             "created_at": iso(doc.created_at) or ""}
    if doc.parent_id is not None:  # a sub-page names its parent by sid; absent on a top-level page, so old hashes hold
        state["parent"] = names.of("document", doc.parent_id)
    return state


def _canvas(session: Session, board: Entry) -> dict[str, list[dict]]:
    """The board's rows with this notebook's ids, a private board's sealed columns as stored."""
    out = {}
    for key, model in CANVAS:
        rows = []
        for row in session.scalars(select(model).where(model.board_id == board.id).order_by(model.id)):
            record = _row(row, _ROW_LEFT_OUT)  # the export's one row shape
            if board.is_private and model in SEALED:
                record.update(raw(session, model, row.id))
            elif model is WhiteboardNode and note_private(session, row.entry_id):
                # A public board's card on a private note: its thread goes as stored, sealed (L-whiteboard-1577).
                record.update(raw(session, model, row.id))
            rows.append(record)
        out[key] = rows
    return out


def _stamp(board: Entry, canvas: dict) -> str:
    """A board's time: the latest of the board's and every row's."""
    times = [iso(board.updated_at) or ""] + [r.get("updated_at") or "" for rows in canvas.values() for r in rows]
    return max(times)


def board_time(session: Session, board: Entry) -> str:
    return _stamp(board, _canvas(session, board))


def board_state(session: Session, board: Entry, names: Names) -> dict[str, Any]:
    canvas = _canvas(session, board)
    refs = {str(n["entry_id"]): names.note(n["entry_id"]) for n in canvas["nodes"]}
    shapes = session.scalars(select(WhiteboardObject).where(WhiteboardObject.board_id == board.id, WhiteboardObject.kind.in_(sync_refs.ALL)))
    notes, things = sync_refs.told([(shape.kind, shape.data) for shape in shapes], names)
    refs.update(notes)
    return {"kind": "board", "sid": note_sid(board, names.device), "content": board.content,
            "board_settings": private_board.raw_settings(board), **import_spaces.sent(session, board.workspace_id),
            "is_private": bool(board.is_private), "is_deleted": bool(board.is_deleted),
            "deleted_at": iso(board.deleted_at), "archived_at": iso(board.archived_at),
            "canvas": canvas, "refs": {k: v for k, v in refs.items() if v}, "things": things, "updated_at": _stamp(board, canvas),
            "created_at": iso(board.created_at)}


def state_of(session: Session, row: Document | Entry, names: Names, sid: str = "") -> dict[str, Any]:
    """The document's or board's state; `sid` for one that arrived just now, which `names` does not know yet."""
    state = document_state(session, row, names) if isinstance(row, Document) else board_state(session, row, names)
    return {**state, "sid": sid or state["sid"]}


def folder_canvas(canvas: dict[str, list[dict]]) -> dict[str, list[dict]]:
    """The export folder's canvas shape: no ids, a parent and a connector's ends named by place,
    so `export_folder._hang_canvas` can hang it here."""
    places = {kind: {row["id"]: i for i, row in enumerate(canvas.get(key) or [])}
              for kind, key in (("node", "nodes"), ("sketch", "sketches"), ("object", "objects"))}
    nodes = [_no_id(row) for row in canvas.get("nodes") or []]
    shapes = [_no_id(row) | {"parent_id": places["object"].get(row.get("parent_id"))} for row in canvas.get("objects") or []]
    return {"nodes": nodes, "sketches": [_line(row, places) for row in canvas.get("sketches") or []], "objects": shapes}


def _no_id(row: dict) -> dict:
    return {k: v for k, v in row.items() if k != "id"}


def _line(row: dict, places: dict) -> dict:
    record = _no_id(row)
    ends = export_folder._link_ends(row.get("data"), places)  # noqa: SLF001  # the export's connector ends
    if ends:
        record["ends"] = ends
    return record


#: What rides in an item's state and is no part of its sameness: its times, what this notebook calls things.
_NOT_HASHED = ("refs", "things", "updated_at", "created_at", "size", "space_named", "privacy_at", "opened_after")


def _portable_board(state: dict) -> dict:
    """What a board's hash covers: its canvas by place and by note sid, no ids and no times
    (`created_at` rides in the state for a new board but is not part of its sameness)."""
    refs = state["refs"]
    canvas = folder_canvas(state["canvas"])
    for row in canvas["nodes"]:
        row["entry_id"] = refs.get(str(row.get("entry_id")))
    canvas["objects"] = [sync_refs.portable(row, state) for row in canvas["objects"]]
    for row in canvas["sketches"]:
        data = sync_refs.loads(row.get("data"))
        if row.get("ends") and data:
            row["data"] = json.dumps({k: v for k, v in data.items() if k not in ("sourceId", "targetId")}, sort_keys=True)
    for rows in canvas.values():
        for row in rows:
            row.pop("updated_at", None)
    return {k: v for k, v in state.items() if k not in ("canvas", *_NOT_HASHED)} | {"canvas": canvas}


def item_hash(state: dict) -> str:
    """Equal on both computers exactly when the item is the same there."""
    if state.get("is_private"):
        counts = {k: len(v) for k, v in (state.get("canvas") or {}).items()}
        return digest([state["kind"], state["sid"], state["updated_at"], state.get("deleted_at"),
                       state.get("archived_at"), counts])
    if state["kind"] == "board":
        return digest(_portable_board(state))
    return digest({k: v for k, v in state.items() if k not in _NOT_HASHED})


def core(state: dict) -> list[str]:
    """What this notebook's copy says, in short hashes, to tell whether anything was added to it: a document by its
    words and by each note it is on, a board by its text and by each thing on it. A sealed one is told by its
    ciphertext, which changes only when someone here writes it. `<hash>@<sid>` leaves with the note it names."""
    own = [state.get(k) or "" for k in ("title", "content", "threads", "file_type", "board_settings", "archived_at",
                                       "deleted_at", "parent")]
    parts = [digest([own])[:12], *(f"{digest([[sid]])[:12]}@{sid}" for sid in state.get("notes") or [])]
    for key, rows in (state.get("canvas") or {}).items():
        for row in rows:
            sid = (state.get("refs") or {}).get(str(row.get("entry_id")), "")
            parts += [f"{digest([part])[:12]}@{sid}" if sid else digest([part])[:12] for part in _said(key, row, state)]
    return sorted(parts)


def _said(key: str, row: dict, state: dict) -> list[list]:
    """A thing on a board, and its comments by themselves: those of a readable board are left out while they are
    ciphertext, for they were sealed with the note of the card and not written here."""
    thing, said = {k: v for k, v in row.items() if k not in ("updated_at", "comments")}, row.get("comments")
    told = said and (state.get("is_private") or isinstance(said, list))
    return [[key, thing], *([[key, row.get("id"), said]] if told else [])]


def file_state(att: Attachment, names: Names, uploads: Path) -> dict[str, Any]:
    sha1 = file_hash.sha1(uploads / att.stored_name)
    name = raw(names.session, Attachment, att.id)["filename"] if note_private(names.session, att.entry_id) else att.filename
    return {"kind": "file", "sid": names.of("file", att.id), "note": names.note(att.entry_id),
            "filename": name, "mime": att.mime, "size": att.size, "sha1": sha1,
            "created_at": iso(att.created_at)}


def _file_stays(att: Attachment, note: Entry | None, uploads: Path, private: set[str]) -> bool:
    """A file with no note, on a private space's note, or sealed with its private note (L-world-class-52)."""
    if note is None or private_space.stays_home(note, private):
        return True
    return bool(note.is_private) and sealed_files.is_sealed(uploads / att.stored_name)


def _shut_since(session: Session, row: Document | Entry) -> dict[str, Any]:
    """When a private one was made so, for the computer whose own copy is open: whether it had seen that."""
    kind = "document" if isinstance(row, Document) else "entry"
    return sync_facts.switches(row, sync_facts.marks(session, [row.id], kind)[row.id]) if row.is_private else {}


def _rows(session: Session, names: Names, uploads: Path) -> Iterator[tuple[dict | None, str, str]]:
    """(state or None when a private space keeps it home, kind, sid) for every item."""
    private = private_space.private_space_ids(session)
    for doc in session.scalars(select(Document).order_by(Document.id)):
        yield (None if private_space.stays_home(doc, private) else document_state(session, doc, names) | _shut_since(session, doc)), "document", names.of("document", doc.id)
    for board in session.scalars(select(Entry).where(Entry.is_board.is_(True)).order_by(Entry.id)):
        yield (None if private_space.stays_home(board, private) else board_state(session, board, names) | _shut_since(session, board)), "board", note_sid(board, names.device)
    # One query for every file and its note; the notes land in the session, so `names.note` finds them there.
    for att, note in session.execute(select(Attachment, Entry).join(Entry, Entry.id == Attachment.entry_id, isouter=True)
                                     .order_by(Attachment.id)).all():
        yield (None if _file_stays(att, note, uploads, private) else file_state(att, names, uploads)), "file", names.of("file", att.id)


def names_for(session: Session, data_dir: Path, device: str) -> Names:
    with including_binned(session):  # one in the bin keeps its name, or it would arrive again as new
        return Names(session, device, sync_state.arrived(data_dir), data_dir)


def version(line: dict) -> str:
    """An item as it was at one time: by its hash alone, a change taken back looks like no change at all."""
    return f"{line['hash']}@{line.get('at')}"


def lines(session: Session, data_dir: Path, device: str) -> list[dict[str, Any]]:
    """One line per document, board and file: kind, sid and the hash of its state; and its time, with the versions of it
    this computer took from another (`had`), by which that one knows a change made from its own."""
    names, had = names_for(session, data_dir, device), sync_state.taken_from_peers(data_dir)
    with including_binned(session), impersonate_workspace(session, ""):
        return [_line_of(state, kind, sid, had.get(f"{kind}|{sid}", [])) if state else {"kind": kind, "sid": sid, "hash": ""}
                for state, kind, sid in _rows(session, names, data_dir / "uploads")]


def _given_up(session: Session, names: Names) -> dict[str, str]:
    """{sid: when} of the documents shut away by their author that left here for it, told on to a third computer. Its
    own closings of notes and boards go in the segment (`sync_segments`)."""
    told = sync_facts.passed_on(session, "document").values()
    return {x["sid"]: x["at"] for x in told if names.local("document", x["sid"]) is None}


def _line_of(state: dict, kind: str, sid: str, had: list[str]) -> dict[str, Any]:
    shut = {"privacy_at": state["privacy_at"]} if state.get("is_private") and state.get("privacy_at") else {}
    return {"kind": kind, "sid": sid, "hash": item_hash(state), "at": state.get("updated_at") or "", "had": had, **shut}


def _told(line: dict[str, Any]) -> dict[str, Any]:
    """The line as the other computer gets it: a document or board in a private space is one to give up (L-general-3380)."""
    return line if line["hash"] or line["kind"] == "file" else {**line, "hash": WITHHELD}


def manifest(session: Session, data_dir: Path, device: str, folder: bool = False, peer: str = "") -> dict[str, Any]:  # noqa: PLR0913
    """The lines, and beside them the links between notes, the space each item is in and the kinds of row `sync_rows`
    carries (`sync_links`, `sync_spaces`; an older version reads past those)."""
    names = names_for(session, data_dir, device)
    shut = [{"kind": "document", "sid": sid, "hash": WITHHELD} for sid in _given_up(session, names)]
    listed = [_told(x) for x in lines(session, data_dir, device)] + shut
    return {"format": FORMAT, "device": device, "items": listed, "digest": digest(listed),
            #: A backup was put back here: a file missing from this list was not removed.
            "behind": sync_state.behind(data_dir, peer),
            "links": sync_links.export(session, device, folder),
            "spaces": sync_spaces.export(session, names, folder, sync_state.spaces_with_peers(data_dir)),
            **{kind.name: sync_rows.export(session, data_dir, names, kind) for kind in sync_kinds.KINDS}}


def find_row(session: Session, names: Names, kind: str, sid: str) -> Any:
    if kind == "board":
        from tessellate.entry.sync_segments import _find  # noqa: PLC0415  # the note lookup, one place

        found = _find(session, names.device, sid)
        return found if found is not None and found.is_board else None
    local = names.local(kind, sid)
    return session.get(Document if kind == "document" else Attachment, local) if local is not None else None


def items(session: Session, data_dir: Path, device: str, kind: str, sids: list[str]) -> list[dict[str, Any]]:
    """The whole state of each asked item that is here and may leave."""
    names = names_for(session, data_dir, device)
    out = []
    with including_binned(session), impersonate_workspace(session, ""):
        if kind == "bytes":
            return sync_bytes.facts(session, data_dir, names, sids[:MAX_ITEMS])
        if kind in _WHOLE:
            return sync_rows.bodies(session, data_dir, names, _WHOLE[kind], sids[:MAX_ITEMS])
        for sid in sids[:MAX_ITEMS]:
            row = find_row(session, names, kind, sid)
            state = _state(session, names, kind, row, data_dir / "uploads") if row is not None else None
            if row is None and kind == "document" and sid in (shut := _given_up(session, names)):
                state = withheld({"kind": kind, "sid": sid, "updated_at": shut[sid], "privacy_at": shut[sid]})
            if state is not None:
                out.append(state)
    return out


def _state(session: Session, names: Names, kind: str, row: Any, uploads: Path) -> dict | None:
    private = private_space.private_space_ids(session)
    if kind == "file":
        return None if _file_stays(row, session.get(Entry, row.entry_id), uploads, private) else file_state(row, names, uploads)
    switches = sync_facts.switches(row, sync_facts.marks(session, [row.id], "document" if kind == "document" else "entry")[row.id])
    if private_space.stays_home(row, private):
        sid = names.of("document", row.id) if kind == "document" else note_sid(row, names.device)
        return withheld({"kind": kind, "sid": sid, "updated_at": iso(row.updated_at) or "", **switches})
    return {**state_of(session, row, names), **switches}


def file_bytes(session: Session, data_dir: Path, device: str, sid: str) -> tuple[bytes, str] | None:
    """An attached file's bytes and type, if it is here and may leave; or one piece of a Library file (`sync_bytes`)."""
    names = names_for(session, data_dir, device)
    if "|" in sid:
        with including_binned(session), impersonate_workspace(session, ""):
            found = sync_bytes.piece(session, data_dir, names, sid)
        return None if found is None else (found, "application/octet-stream")
    with impersonate_workspace(session, ""):
        att = find_row(session, names, "file", sid)
        if att is None or _state(session, names, "file", att, data_dir / "uploads") is None:
            return None
        path = data_dir / "uploads" / att.stored_name
        #: Sealed bytes stay home (L-world-class-52): a note private before it joined.
        return (path.read_bytes(), att.mime) if sealed_files.plain_file(path) else None
