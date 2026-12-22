"""Documents, boards and attached files into this notebook (WORLD_CLASS_PLAN B6, decision 13).

After the notes, `pull_extras` reads the other computer's manifest
(`sync_extras.manifest`), asks for the items whose hash differs from this
notebook's copy, and applies each with the notes' rule: the later
`updated_at` wins the whole item, on a tie the larger device id, and a
document's words that lose are kept as a version in its History. Each item
commits on its own, so a pull cut off part way is simply run again.

A file is fetched once, checked against its SHA-1, and never changes after;
one removed on the other computer is removed here when it came from there
or the other computer had listed it before. A private document or board
opens only with both keys (decision 12); without them it waits, and the
Settings line says private items stay unreadable.
"""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from tessellate.core import crypto, events, file_drop, sealed_files, sync_state, vault, clock
from tessellate.core.database_base import SealOrHide, note_private
from tessellate.core.database import (
    Attachment,
    Document,
    DocumentLink,
    DocumentRevision,
    Entry,
    impersonate_workspace,
)
from tessellate.core.database_models_more import AuditLog
from tessellate.entry import (
    export_folder, import_spaces, manager, private_board, private_files, private_space, sync_extras, sync_keys, sync_kinds, sync_links,
    sync_rows, sync_spaces,
)
from tessellate.entry import sync_facts, sync_segments
from tessellate.entry.bin import including_binned, purge_document
from tessellate.repo import documents as document_repo
from tessellate.entry.sync_segments import DAMAGED, KEY_PREFIX, SegmentError, _find, _hold_time, withdraw, withdraw_verdict

#: How many files one pull fetches at most; the rest come at the next.
MAX_FILES = 200


def _when(text: object) -> datetime | None:
    """A stamp as naive UTC, the way the columns hold it."""
    try:
        found = datetime.fromisoformat(text) if isinstance(text, str) and text else None
    except ValueError:
        return None
    return clock.naive_utc(found)


#: `<device>:<local id>` (sync_extras.Names.of): letters, digits, `_` and `-` only. A sid becomes a file name in a
#: sync folder (folder_sync._blob_name), so a peer's sid with a separator or `..` is refused with its manifest.
_SID = re.compile(r"[A-Za-z0-9]{1,64}:[A-Za-z0-9_-]{1,64}")


def checked(answer: object, peer: str) -> list[dict]:
    """The manifest's lines, or SegmentError before anything is fetched."""
    if not isinstance(answer, dict) or answer.get("format") != sync_extras.FORMAT or answer.get("device") != peer:
        raise SegmentError(DAMAGED)
    lines = answer.get("items")
    if not isinstance(lines, list) or answer.get("digest") != sync_extras.digest(lines):
        raise SegmentError(DAMAGED)
    if not all(isinstance(x, dict) and x.get("kind") in sync_extras.KINDS and isinstance(x.get("sid"), str)
               and _SID.fullmatch(x["sid"]) and isinstance(x.get("hash"), str) and isinstance(x.get("had", []), list) for x in lines):
        raise SegmentError(DAMAGED)
    return lines


def _theirs_win(mine: datetime | None, item: dict, me: str, peer: str) -> bool:
    theirs = _when(item.get("updated_at"))
    if theirs is None:
        return False
    mine = clock.naive_utc(mine)
    return mine is None or theirs > mine or (theirs == mine and peer > me)


def _opened(value: str, both: sync_keys.Keys | None) -> str | None:
    """A sealed value from the other computer sealed again with this one's key; None without both keys."""
    if not value or not crypto.is_encrypted(value):
        return value
    if both is None:
        return None
    try:
        return crypto.encrypt(both[1], crypto.decrypt(both[0], value))
    except crypto.DecryptionError:
        return None


def _plain(value: str, key: bytes) -> str | None:
    try:
        return crypto.decrypt(key, value) if value and crypto.is_encrypted(value) else value
    except crypto.DecryptionError:
        return None


class Apply:
    """One pull's items into this notebook."""

    def __init__(self, session: Session, data_dir: Path, me: str, peer: str, both: sync_keys.Keys | None) -> None:
        self.session, self.data_dir, self.me, self.peer, self.both = session, data_dir, me, peer, both
        #: The folder's withheld markers are taken back by their author alone; the home network's are sealed here too.
        self.folder = False
        self.names = sync_extras.names_for(session, data_dir, me)
        #: Items changed only on the other computer since the last sync: theirs, whatever the times.
        self.force: set[str] = set()
        #: Boards of this notebook's kept beside the other computer's version, to be said.
        self.boards_kept = 0
        #: Removal marks held until `flush`: one write of sync-state per page. A removal mark lost to a
        #: crash is safe (the file is already gone and is removed again). A mark for a created row is NOT
        #: batched: it is written before the commit, because a committed row with no mark is published
        #: as this computer's own and fetched back as a duplicate.
        self.marks: list[tuple[str, str, int | None, str]] = []
        #: (document id, the parent's sid) for each document written this pull: the parent may land after its
        #: child, so the links are made once every document is in (`link_parents`).
        self.parents: list[tuple[int, str | None]] = []

    def link_parents(self) -> None:
        """Sub-pages put under their parents by sid. A parent that is not here, or a loop, leaves the page where it was."""
        pending, self.parents = self.parents, []
        if not pending:
            return
        self.names = sync_extras.names_for(self.session, self.data_dir, self.me)
        for doc_id, sid in pending:
            doc = self.session.get(Document, doc_id)
            if doc is None:
                continue
            if sid is None:
                doc.parent_id = None
                continue
            local = self.names.local("document", sid)
            parent = self.session.get(Document, local) if local is not None else None
            if parent is not None and not document_repo.would_cycle(self.session, doc.id, parent.id):
                doc.parent_id = parent.id
        self.session.commit()

    def flush(self) -> None:
        marks, self.marks = self.marks, []
        sync_state.save_arrived_many(self.data_dir, marks)

    def _note_id(self, sid: object) -> int | None:
        entry = _find(self.session, self.me, sid) if isinstance(sid, str) and ":" in sid else None
        return entry.id if entry is not None else None

    # --- documents -------------------------------------------------------------

    def _mine_stays(self, row: Any, item: dict) -> bool:
        """Changed on both and this copy is the later: it stays."""
        if row is None or item["sid"] in self.force:
            return False
        #: A board's time is its latest row's too, as the other computer's is told (`sync_extras.board_state`).
        at = _when(sync_extras.board_time(self.session, row)) if item["kind"] == "board" else row.updated_at
        return not _theirs_win(at, item, self.me, self.peer)

    def _shut(self, row: Any, item: dict) -> bool:
        """It is in a private space here, or would land in one, and this notebook is locked."""
        return import_spaces.closed(self.session, item) if row is None else row.sealed_by_space and vault.key() is None

    def _only_elsewhere(self, kind: str, row: Any, item: dict) -> bool:
        """The two copies differ in nothing but the space they are in, which `sync_spaces` settles: no conflict."""
        states = {"document": sync_extras.document_state, "board": sync_extras.board_state}
        mine = states[kind](self.session, row, self.names)
        return sync_extras.item_hash({**mine, "space": item.get("space")}) == sync_extras.item_hash(item)

    def _words(self, item: dict) -> dict | None:
        words = {k: item.get(k) or "" for k in ("title", "content", "threads")}
        if not item.get("is_private"):
            return words
        words = {k: _opened(v, self.both) for k, v in words.items()}
        return None if any(v is None for v in words.values()) else words

    def _privacy(self, row: Any, item: dict) -> tuple[bool, str]:
        """(private, since when) for this copy once it is settled: the later switch wins, as for a note (L-general-3381).
        In a private space here it stays private; so it does against an older version, which sends no time."""
        private, at = bool(item.get("is_private")), item.get("privacy_at") or ""
        if row is None:
            return private, at
        if row.sealed_by_space or (private and "privacy_at" not in item):
            return True, at
        mine = {"is_private": bool(row.is_private), "privacy_at": sync_extras.privacy_at(self.session, row)}
        won, since = sync_facts.privacy(mine, {"is_private": private, "privacy_at": at})
        return won, since or ""

    @staticmethod
    def _needs_key(row: Any, item: dict, private: bool) -> bool:
        """One of the two copies has to be sealed or opened to settle it, and this notebook is locked."""
        return row is not None and vault.key() is None and {bool(row.is_private), bool(item.get("is_private"))} != {private}

    def _settle(self, row: Any, private: bool, at: str) -> bool:
        """The row private or readable as `_privacy` said, its time as it was; True when that changed it."""
        if bool(row.is_private) == private:
            return False
        was = row.updated_at
        private_space.switch(self.session, row, private, at)
        sync_segments.mark_sealed(self.session, private)
        _hold_time(self.session, row, was)
        return True

    def _close_document(self, item: dict) -> str:
        """A document in a private space on the other computer: `sync_segments.close_copy`, for a document."""
        local = self.names.local("document", item["sid"])
        doc = self.session.get(Document, local) if local is not None else None
        if doc is None or doc.is_private or not (now := self._privacy(doc, item))[0]:
            return "same"
        if item["sid"].partition(":")[0] == self.peer and not sync_segments._changed_here(self.session, "document", doc.id)[0]:  # noqa: SLF001
            return self._purge_document(doc, item["sid"])
        if vault.key() is None:
            return "waiting"
        self._settle(doc, *now)
        return "applied"

    def _withdraw_document(self, item: dict) -> str:
        """A document made private on the other computer after it came here in the clear (INBOX 1783): gone with
        its History and the words in its log, unless it was written or changed here, which stays and says so once."""
        local = self.names.local("document", item["sid"])
        doc = self.session.get(Document, local) if local is not None else None
        if doc is None or doc.is_private:
            return "same"
        verdict = withdraw_verdict(self.session, self.me, item["sid"], ("document", doc.id))
        return self._purge_document(doc, item["sid"]) if verdict == "purge" else verdict

    def _purge_document(self, doc: Document, sid: str) -> str:
        self.session.execute(update(AuditLog).where(AuditLog.entity_type == "document", AuditLog.entity_id == doc.id)
                             .values(detail=None, payload={"private": True}))
        purge_document(self.session, doc)
        self.marks.append(("document", sid, None, ""))
        return "applied"

    def _settled(self, row: Any, item: dict) -> tuple[bool, str] | None:
        """What `_privacy` says, or None while this notebook is locked and the item needs its key."""
        if self._shut(row, item):
            return None
        private, at = self._privacy(row, item)
        return None if self._needs_key(row, item, private) else (private, at)

    def _shut_document(self, item: dict) -> str:
        if not self.folder:
            return self._close_document(item)
        # Only the author withdraws its own from a folder.
        return self._withdraw_document(item) if item["sid"].partition(":")[0] == self.peer else "same"

    def _new_document(self, item: dict) -> Document:
        #: Made when it was made there; an older peer sends no created_at, so its first saved time stands in.
        #: Aware UTC, as `stamp()` writes it: the arrived mark is this time's iso and must read back the same.
        made = _when(item.get("created_at")) or _when(item.get("updated_at"))
        made = made.replace(tzinfo=timezone.utc) if made else None
        doc = Document(workspace_id=import_spaces.land(self.session, item), **({"created_at": made} if made else {}))
        self.session.add(doc)
        return doc

    def document(self, item: dict) -> str:
        if item.get("withheld") is True:
            return self._shut_document(item)
        words = self._words(item)
        if words is None:
            return "waiting"
        local = self.names.local("document", item["sid"])
        doc = self.session.get(Document, local) if local is not None else None
        settled = self._settled(doc, item)
        if settled is None:
            return "waiting"
        private, at = settled
        if not private:
            words = {k: _plain(v, vault.key() or b"") for k, v in words.items()}
        if self._mine_stays(doc, item):
            switched = self._settle(doc, private, at)
            if not self._only_elsewhere("document", doc, item) and self._keep_theirs(doc, words):
                return "conflicts"
            return "applied" if switched else "same"
        created = doc is None
        if created:
            doc = self._new_document(item)
        else:
            self._settle(doc, private, at)
            self._keep_mine(doc, words)
        self._write_document(doc, item, words)
        if created:
            sync_state.save_arrived(self.data_dir, "document", item["sid"], doc.id, sync_extras.mark(doc))
            self._log_switch("document", doc, at)
        manager.log_action(self.session, "created" if created else "edited", "document", doc.id, "from the other computer")
        return "applied"

    def _log_switch(self, kind: str, row: Any, at: str) -> None:
        """When a new copy was made private or readable, for the next comparison and the computers this one syncs with."""
        if _when(at):
            manager.log_action(self.session, "edited", kind, row.id, sync_facts.switched(bool(row.is_private), at))

    def _write_document(self, doc: Document, item: dict, words: dict) -> None:
        if doc.id is None:
            doc.is_private = bool(item.get("is_private"))
        # Any other is private or readable as `_settle` left it, whichever words won.
        title = words["title"] if doc.is_private else words["title"][:200]
        doc.title, doc.content, doc.threads = title or "Untitled", words["content"], words["threads"]
        doc.file_type = str(item.get("file_type") or "md")[:20]
        doc.archived_at, doc.deleted_at = _when(item.get("archived_at")), _when(item.get("deleted_at"))
        self.session.flush()
        parent = item.get("parent")
        self.parents.append((doc.id, parent if isinstance(parent, str) and _SID.fullmatch(parent) else None))
        self._links(doc, item.get("notes"))
        doc.updated_at = _when(item["updated_at"])
        self.session.flush()

    def _keep_mine(self, doc: Document, theirs: dict) -> None:
        """This notebook's words, kept in the document's History before different ones replace them.

        A private document's are kept as stored, sealed with this key already."""
        own = sync_extras.document_state(self.session, doc, self.names)
        key = vault.key() or b""
        same = [_plain(own[k], key) if key else own[k] for k in ("title", "content")] == [
            _plain(theirs[k], key) if key else theirs[k] for k in ("title", "content")]
        if not same:
            self.session.add(DocumentRevision(document_id=doc.id, title=own["title"] or "", content=own["content"] or "",
                                              source="edit", name="Before the other computer's version"))

    def _keep_theirs(self, doc: Document, theirs: dict) -> bool:
        """Changed on both and this one is later: the other computer's words go in History, not lost. False when they
        are this one's already, or are there from an earlier sync."""
        key = vault.key() or b""
        had = [sync_extras.document_state(self.session, doc, self.names), *(
            {"title": r.title, "content": r.content} for r in self.session.scalars(
                select(DocumentRevision).where(DocumentRevision.document_id == doc.id)))]
        words = [_plain(theirs[k], key) for k in ("title", "content")]
        if words in [[_plain(h[k], key) for k in ("title", "content")] for h in had]:
            return False
        self.session.add(DocumentRevision(document_id=doc.id, title=theirs["title"] or "", content=theirs["content"] or "",
                                          source="edit", name="The other computer's version"))
        return True

    def _links(self, doc: Document, sids: object) -> None:
        wanted = {self._note_id(s) for s in sids} - {None} if isinstance(sids, list) else set()
        have = set(self.session.scalars(select(DocumentLink.entry_id).where(DocumentLink.document_id == doc.id)))
        if have - wanted:
            self.session.execute(delete(DocumentLink).where(DocumentLink.document_id == doc.id,
                                                            DocumentLink.entry_id.in_(have - wanted)))
        for entry_id in sorted(wanted - have):
            self.session.add(DocumentLink(document_id=doc.id, entry_id=entry_id))

    # --- boards ----------------------------------------------------------------

    def _board_words(self, item: dict) -> tuple[dict, str, str | None] | None:
        """The board's rows, text and settings as they are stored here, or
        `None` while any of the three does not open: they wait together, so
        they never disagree (L-whiteboard-168)."""
        canvas = item.get("canvas") if isinstance(item.get("canvas"), dict) else {}
        content = item.get("content") or ""
        settings = item.get("board_settings")
        if item.get("is_private"):
            canvas, content = self._opened_canvas(canvas), _opened(content, self.both)
            if isinstance(settings, str) and settings:
                # Opened with the sender's key (the flush seals them with this one's, L-whiteboard-167).
                settings = _plain(settings, self.both[0]) if self.both is not None else None
                if settings is None:
                    return None
        else:
            canvas = self._opened_threads(canvas)
        return None if canvas is None or content is None else (canvas, content, settings)

    def _shut_board(self, item: dict) -> str:
        if not self.folder:
            return sync_segments.close_copy(self.session, self.me, self.peer, item, self.data_dir / "uploads")
        if item["sid"].partition(":")[0] != self.peer:
            return "same"
        return withdraw(self.session, self.me, item, self.data_dir / "uploads")

    def _new_board(self, item: dict) -> Entry:
        board = Entry(content="", client_key=KEY_PREFIX + item["sid"], is_board=True,
                      workspace_id=import_spaces.land(self.session, item))
        #: The day it was made on the other computer, not the day it arrived (a missing stamp keeps now).
        board.created_at = _when(item.get("created_at")) or board.created_at
        self.session.add(board)
        self.session.flush()
        return board

    def board(self, item: dict) -> str:
        if item.get("withheld") is True:
            return self._shut_board(item)
        opened = self._board_words(item)
        if opened is None:
            return "waiting"
        board = _find(self.session, self.me, item["sid"])
        settled = self._settled(board, item)
        if settled is None:
            return "waiting"
        private, at = settled
        if self._mine_stays(board, item):
            switched = self._settle(board, private, at)
            return "conflicts" if not self._only_elsewhere("board", board, item) else "applied" if switched else "same"
        created = board is None
        if not created and item["sid"] not in self.force and not self._keep_my_board(board, item, opened, private, at):
            return "waiting"
        if created:
            board = self._new_board(item)
        self._write_board(board, item, *opened)  # as it is there, then private or readable as it is to be here
        self._seal_board(board, private, at)
        if created:
            self._log_switch("entry", board, at)
        if private_space.is_private_space(self.session, board.workspace_id):
            self.session.commit()  # what is new there is sealed as it commits, which moves the board's time
            _hold_time(self.session, board, _when(item["updated_at"]))
        manager.log_action(self.session, "created" if created else "edited", "entry", board.id, "from the other computer")
        return "applied"

    def _seal_board(self, board: Entry, private: bool, at: str) -> None:
        if board.sealed_by_space:
            private_space.seal_entry(self.session, board)
        else:
            self._settle(board, private, at)

    def _keep_my_board(self, board: Entry, item: dict, theirs: tuple, private: bool, at: str) -> bool:  # noqa: PLR0913
        """This notebook's board, changed since the last sync too, kept as a board of its own before the other one
        replaces it: a board has no History. False when it does not open, and then nothing is replaced."""
        own, key, both = sync_extras.board_state(self.session, board, self.names), vault.key(), self.both
        try:
            self.both = (key, key) if key else None
            mine = self._board_words(own)
        finally:
            self.both = both
        if mine is None:
            return False
        if self._face(mine, own) == self._face(theirs, item):
            return True
        first, *rest = (_plain(mine[1], key or b"") or "").split("\n")
        words = "\n".join([f"{first} (before the other computer's version)", *rest])
        copy = Entry(content="", is_board=True, workspace_id=board.workspace_id, created_at=board.created_at)
        self.session.add(copy)
        self.session.flush()
        state = {**own, "is_private": own["is_private"] or private}
        self._write_board(copy, state, mine[0], crypto.encrypt(key, words) if state["is_private"] and key else words, mine[2])
        if board.sealed_by_space:
            private_space.seal_entry(self.session, copy)
        elif state["is_private"]:
            self._log_switch("entry", copy, at)
        manager.log_action(self.session, "created", "entry", copy.id, "changed on both computers")
        self.boards_kept += 1
        return True

    @staticmethod
    def _face(words: tuple, item: dict) -> dict:
        """What the board shows, by note sid and in the clear, to tell two versions apart."""
        key = vault.key() or b""
        shown = sync_extras._portable_board({"canvas": words[0], "refs": item.get("refs") or {}})  # noqa: SLF001
        return {**shown, "words": [_plain(words[1], key), _plain(words[2] or "", key) or None]}

    def _write_board(self, board: Entry, item: dict, canvas: dict, content: str, settings: str | None) -> None:
        board.content = content
        private_board.put_settings_text(board, settings)
        board.is_private, board.is_deleted = bool(item.get("is_private")), bool(item.get("is_deleted"))
        board.deleted_at, board.archived_at = _when(item.get("deleted_at")), _when(item.get("archived_at"))
        # The bulk deletes below skip the flush hook: what the board showed is looked at before the commit (L-general-789).
        private_files.queue_release(self.session, private_files.board_media(self.session, [board.id], flush=False))
        for _, model in reversed(sync_extras.CANVAS):
            self.session.execute(delete(model).where(model.board_id == board.id))
        refs = item.get("refs") if isinstance(item.get("refs"), dict) else {}
        idmap = {int(k): self._note_id(v) for k, v in refs.items() if k.isdigit()}
        export_folder._hang_canvas(self.session, board, sync_extras.folder_canvas(canvas),  # noqa: SLF001
                                   {k: v for k, v in idmap.items() if v is not None}, [])
        self.session.flush()
        board.updated_at = _when(item["updated_at"])
        self.session.flush()

    def _opened_canvas(self, canvas: dict) -> dict | None:
        """A private board's rows in the clear, to hang here (the flush seals them with this key)."""
        if self.both is None:
            return None
        out = {}
        for key, model in sync_extras.CANVAS:
            rows = []
            for row in canvas.get(key) or []:
                opened = {name: _plain(row.get(name) or "", self.both[0]) for name in sync_extras.SEALED.get(model, ())}
                if any(v is None for v in opened.values()):
                    return None
                rows.append({**row, **opened})
            out[key] = rows
        return out

    def _opened_threads(self, canvas: dict) -> dict | None:
        """A public board's cards on private notes carry their threads sealed
        (L-whiteboard-1577): opened with the sender's key, sealed here again by
        the flush as the note is private; without both keys the board waits."""
        nodes = []
        for row in canvas.get("nodes") or []:
            thread = row.get("comments")
            if isinstance(thread, str) and crypto.is_encrypted(thread):
                opened = _plain(thread, self.both[0]) if self.both is not None else None
                try:
                    thread = json.loads(opened) if opened is not None else None
                except ValueError:
                    thread = None
                if not isinstance(thread, list):
                    return None
                row = {**row, "comments": thread}
            nodes.append(row)
        return {**canvas, "nodes": nodes}

    # --- files -----------------------------------------------------------------

    def file(self, item: dict, data: bytes | None) -> str:
        note = self._note_id(item.get("note"))
        name = str(item.get("filename") or "file")
        if crypto.is_encrypted(name):  # a private note's: its name comes sealed with the sender's key
            name = _plain(name, self.both[0]) if self.both is not None else None
        if note is None or data is None or name is None:
            return "waiting"
        if hashlib.sha1(data, usedforsecurity=False).hexdigest() != item.get("sha1"):
            raise SegmentError(DAMAGED)
        name = name[:255]
        stored = f"{uuid.uuid4().hex}{Path(name).suffix[:12].lower()}"
        uploads = self.data_dir / "uploads"
        uploads.mkdir(parents=True, exist_ok=True)
        #: L-general-786: a private note's file is sealed as it lands while the key is held; without
        #: it, plain until the next unlock's sweep (`entry/private_files.after_grant`) seals it.
        private = note_private(self.session, note)
        waits = private and vault.key() is None
        file_drop.unless_committed(self.session, uploads / stored)
        if private and not waits:
            sealed_files.append(uploads / stored, data, sealed=True)
        else:
            (uploads / stored).write_bytes(data)
        #: The name waits for that sweep too: `SealOrHide` lets the row in without the key, then the name is put beside it.
        att = Attachment(entry_id=note, filename=SealOrHide(name) if waits else name, stored_name=stored,
                         mime=str(item.get("mime") or "application/octet-stream")[:100], size=len(data))
        self.session.add(att)
        self.session.flush()
        if waits:
            self.session.execute(update(Attachment.__table__).where(Attachment.__table__.c.id == att.id).values(filename=name))
            self.session.expire(att, ["filename"])
        sync_state.save_arrived(self.data_dir, "file", item["sid"], att.id, sync_extras.mark(att))
        manager.log_action(self.session, "edited", "entry", note, f"a file from the other computer: {name}")
        return "applied"

    def remove_file(self, sid: str) -> None:
        local = self.names.local("file", sid)
        att = self.session.get(Attachment, local) if local is not None else None
        if att is not None:
            file_drop.after_commit(self.session, self.data_dir / "uploads" / att.stored_name)
            self.session.delete(att)
            manager.log_action(self.session, "edited", "entry", att.entry_id, f"a file removed on the other computer: {att.filename}")
        if not sid.startswith(f"{self.me}:"):
            self.marks.append(("file", sid, None, ""))


def _key(kind: str, sid: str) -> str:
    return f"{kind}|{sid}"


def _wanted(session: Session, data_dir: Path, me: str, peer: str, lines: list[dict]) -> tuple[dict, set, dict]:
    """The sids to fetch by kind, those changed only there (taken whatever the times), and the
    hashes both sides now agree on.

    Three-way, against the hash both had at the last sync: a removed row (a
    drawing rubbed out) changes no time, so the times alone would let the
    other side's older copy bring it back."""
    again = sync_state.behind(data_dir, peer)
    here = {_key(x["kind"], x["sid"]): x for x in sync_extras.lines(session, data_dir, me)}
    base = sync_state.agreed(data_dir, peer)
    out: dict[str, list[str]] = {kind: [] for kind in sync_extras.KINDS}
    force, agreed = set(), {}
    for line in lines:
        key = _key(line["kind"], line["sid"])
        mine, was = here.get(key), base.get(key)
        if line["hash"] and mine and mine["hash"] == line["hash"]:
            agreed[key] = _agreed(line, mine.get("at"))
        elif _nothing_to_take(line, mine):
            continue
        elif _only_here(line, mine, was):
            agreed[key] = was  # kept, or the next sync would bring theirs back
        elif mine is not None or _may_return(session, me, line, again):
            out[line["kind"]].append(line["sid"])
            if _only_there(line, mine, was):
                force.add(line["sid"])
    return out, force, agreed


def _nothing_to_take(line: dict, mine: dict | None) -> bool:
    """The other computer has nothing to send, this one has the file, or there is nothing here to give up."""
    if not line["hash"] or (line["kind"] == "file" and mine is not None):
        return True
    return line["hash"] == sync_extras.WITHHELD and not (mine and mine["hash"])


def _may_return(session: Session, me: str, line: dict, again: bool) -> bool:
    """One of this notebook's own is not fetched back, but after a backup was put back, where the log does not say it
    was deleted."""
    device, _, number = line["sid"].partition(":")
    if device != me:
        return True
    kind = "entry" if line["kind"] == "board" else line["kind"]
    return again and number.isdigit() and int(number) not in sync_facts.gone_here(session, kind)


def _agreed(line: dict, mine: str | None = None, taken: bool = True) -> dict:
    return {"hash": line["hash"], "at": line.get("at"), "had": line.get("had", []), "mine": mine, "taken": taken}


def _only_here(line: dict, mine: dict | None, was: dict | None) -> bool:
    """Changed or removed here, and unchanged there since the last sync. One that reads as it did then may have been
    changed and put back: its time moved, or it took this very one in between (the bin moves no time)."""
    if was is None or was["hash"] != line["hash"]:
        return False
    if mine is None:
        return True
    ours = sync_extras.version(mine)
    return line.get("at") == was.get("at") and (ours not in line.get("had", []) or ours in was.get("had", []))


def _only_there(line: dict, mine: dict | None, was: dict | None) -> bool:
    """Not here, or unchanged here since the last sync, or theirs is made from this very one."""
    if mine is None:
        return True
    unchanged = was is not None and was["hash"] == mine["hash"] and was.get("mine") in (None, mine.get("at"))
    return unchanged or sync_extras.version(mine) in line.get("had", [])


def _gone_files(data_dir: Path, me: str, peer: str, lines: list[dict]) -> list[str]:
    """Files removed on the other computer: ones that came from there, or of this notebook's it had listed."""
    listed = {x["sid"] for x in lines if x["kind"] == "file"}
    came = [s for s in sync_state.arrived(data_dir).get("file", {}) if s.startswith(f"{peer}:")]
    seen = sync_state.peer(data_dir, peer).get("seen_files") or []
    return [s for s in came + [s for s in seen if isinstance(s, str)] if s not in listed]


def _apply_kind(session: Session, link: Any, apply: Apply, kind: str, sids: list[str],  # noqa: PLR0913
                report: dict, agreed: dict, listed: dict) -> None:
    for start in range(0, len(sids), sync_extras.MAX_ITEMS):
        for item in link.items(kind, sids[start:start + sync_extras.MAX_ITEMS], apply.me):
            if not (isinstance(item, dict) and item.get("kind") == kind and item.get("sid") in sids):
                continue
            outcome = getattr(apply, kind)(item)
            report[outcome] += 1
            session.commit()
            if outcome == "applied" or (outcome == "same" and not item.get("withheld")):
                agreed[_key(kind, item["sid"])] = _agreed(listed[_key(kind, item["sid"])], taken=outcome == "applied")
        apply.flush()


def _apply_files(session: Session, link: Any, apply: Apply, sids: list[str], report: dict) -> None:
    for start in range(0, len(sids), sync_extras.MAX_ITEMS):
        for item in link.items("file", sids[start:start + sync_extras.MAX_ITEMS], apply.me):
            if isinstance(item, dict) and item.get("sid") in sids:
                known = apply._note_id(item.get("note")) is not None  # noqa: SLF001
                report[apply.file(item, link.file(item["sid"], apply.me) if known else None)] += 1
                session.commit()
        apply.flush()


def pull_extras(session: Session, data_dir: Path, link: Any, me: str, both: sync_keys.Keys | None) -> dict[str, int]:
    """Documents, boards, files and the links between notes from the paired computer; counts by outcome."""
    peer = link.name
    answer = link.manifest(me)
    lines = checked(answer, peer)
    apply = Apply(session, data_dir, me, peer, both)
    apply.folder = bool(getattr(link, "withdraws", False))
    if sync_state.take_restored(data_dir):
        with impersonate_workspace(session, ""):
            for kind in sync_kinds.KINDS:
                sync_rows.forget_lost(session, data_dir, apply.names, kind)
    report = {"applied": 0, "same": 0, "conflicts": 0, "waiting": 0}
    wanted, apply.force, agreed = _wanted(session, data_dir, me, peer, lines)
    listed = {_key(x["kind"], x["sid"]): x for x in lines}
    try:
        with events.acting_as(f"sync:{peer}"), including_binned(session), impersonate_workspace(session, ""):
            for kind in ("document", "board"):
                _apply_kind(session, link, apply, kind, wanted[kind], report, agreed, listed)
                if kind == "document":
                    apply.link_parents()
            _apply_files(session, link, apply, wanted["file"][:MAX_FILES], report)
            for sid in [] if answer.get("behind") is True else _gone_files(data_dir, me, peer, lines):
                apply.remove_file(sid)
                session.commit()
            links = sync_links.pull(session, me, answer.get("links"), both)
            places = sync_state.peer(data_dir, peer).get("spaces")
            places = dict(places) if isinstance(places, dict) else {}
            report["applied"] += sync_spaces.pull(session, apply.names, answer.get("spaces"), places)
            sync_state.save_peer(data_dir, peer, spaces=places)
            for kind in sync_kinds.KINDS:
                for outcome, count in sync_rows.pull(session, data_dir, apply.names, peer, answer.get(kind.name), kind).items():
                    report[outcome] += count
    finally:
        apply.flush()
    sync_segments.scrub_sealed(session)
    own = sorted(x["sid"] for x in lines if x["kind"] == "file" and x["sid"].startswith(f"{me}:"))
    sync_state.save_peer(data_dir, peer, seen_files=own, synced=agreed)
    return {**report, "conflicts": report["conflicts"] + apply.boards_kept, "waiting": report["waiting"] + links["waiting"], "links": links["links"]}
