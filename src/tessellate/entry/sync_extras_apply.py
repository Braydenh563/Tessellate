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
import uuid
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from functools import partial
from pathlib import Path
from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from tessellate.core import (
    clock,
    crypto,
    docthreads,
    events,
    file_drop,
    sealed_files,
    sync_state,
    vault,
)
from tessellate.core.database import (
    Attachment,
    Document,
    DocumentLink,
    DocumentRevision,
    Entry,
    impersonate_workspace,
)
from tessellate.core.database_base import SealOrHide, note_private
from tessellate.core.database_models_more import AuditLog
from tessellate.entry import (
    export_folder,
    import_spaces,
    manager,
    private_board,
    private_files,
    private_space,
    sync_bytes,
    sync_extras,
    sync_facts,
    sync_here,
    sync_keys,
    sync_kinds,
    sync_links,
    sync_refs,
    sync_rows,
    sync_segments,
    sync_spaces,
)
from tessellate.entry.bin import including_binned, purge_document
from tessellate.entry.sync_base import Base
from tessellate.entry.sync_segments import (
    DAMAGED,
    KEY_PREFIX,
    SID,
    SegmentError,
    _find,
    _hold_time,
    commit_one,
)
from tessellate.repo import documents as document_repo

#: How many files one pull fetches at most; the rest come at the next.
MAX_FILES = 200


def _when(text: object) -> datetime | None:
    """A stamp as naive UTC, the way the columns hold it."""
    return clock.naive_utc(sync_facts.when(text))


def checked(answer: object, peer: str) -> list[dict]:
    """The manifest's lines, or SegmentError before anything is fetched. One not in order in a list that came whole is
    left out, as a note is (`sync_segments.check`): it would refuse every document and board at every sync."""
    if not isinstance(answer, dict) or answer.get("format") != sync_extras.FORMAT or answer.get("device") != peer:
        raise SegmentError(DAMAGED)
    lines = answer.get("items")
    if not isinstance(lines, list) or answer.get("digest") != sync_extras.digest(lines):
        raise SegmentError(DAMAGED)
    return [x for x in lines if isinstance(x, dict) and _line(x)]


def _line(x: dict) -> bool:
    kind, sid, had = x.get("kind"), x.get("sid"), x.get("had", [])
    return (isinstance(kind, str) and kind in sync_extras.KINDS and isinstance(sid, str) and bool(SID.fullmatch(sid))
            and isinstance(x.get("hash"), str) and all(isinstance(x.get(k, ""), str) for k in ("at", "privacy_at"))
            and isinstance(had, list) and all(isinstance(v, str) for v in had))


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


def _logged(row: Any) -> str:
    """What the log calls it."""
    return "document" if isinstance(row, Document) else "entry"


class Apply:
    """One pull's items into this notebook."""

    def __init__(self, session: Session, data_dir: Path, me: str, peer: str, both: sync_keys.Keys | None) -> None:
        self.session, self.data_dir, self.me, self.peer, self.both = session, data_dir, me, peer, both
        #: Whether the items come from a sync folder, where the two computers may share nobody who knows (`sync_here.close`).
        self.folder = False
        #: Of the item being applied: whether this copy was changed here since the last sync (`sync_base.changed`; unknown
        #: counts), and the copy itself once it is applied, None when it is not here or left.
        self.ours, self.row = True, None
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

    def link_nodes(self, base: Base) -> None:
        """The map nodes that stand for something this pull brought after the map (`sync_refs`)."""
        self.names = sync_extras.names_for(self.session, self.data_dir, self.me)
        sync_refs.find_waiting(self.session, sync_refs.finder(self.session, self.names, self._note_id), base.unmoved)

    def flush(self) -> None:
        marks, self.marks = self.marks, []
        sync_state.save_arrived_many(self.data_dir, marks)

    def _note_id(self, sid: object) -> int | None:
        entry = _find(self.session, self.me, sid) if isinstance(sid, str) and ":" in sid else None
        return entry.id if entry is not None else None

    def commit(self, work: Callable[[], str], report: dict[str, int]) -> str:
        """`commit_one`; what it did not write leaves no mark: a copy that is still here must keep its name, or the
        other computer could not take it back."""
        marks, parents = len(self.marks), len(self.parents)
        outcome = ""
        try:
            outcome = commit_one(self.session, work, report)
        finally:
            if outcome in ("", "damaged", "waiting"):
                del self.marks[marks:], self.parents[parents:]
        return outcome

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
        In a private space here it stays private."""
        private, at = bool(item.get("is_private")), item.get("privacy_at") or ""
        if row is None or private_space.held_shut(self.session, row):
            return private or row is not None, at
        won, since = sync_facts.privacy({"is_private": bool(row.is_private), **sync_facts.switches(row, self._mark(row))},
                                        {**item, "is_private": private})
        return won, since or ""

    def _mark(self, row: Any) -> sync_facts.Marks:
        return sync_facts.marks(self.session, [row.id], _logged(row))[row.id]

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

    def _close_document(self, item: dict, doc: Document | None) -> str:
        """A document made private or shut in a private space on the other computer after it came here in the clear
        (INBOX 1783, L-general-3380): `sync_segments.close_copy`, for a document."""
        if doc is None:
            return "same"

        def take_back() -> bool:
            return item["sid"].partition(":")[0] == self.peer and not self.ours and not sync_here.changed(
                self.session, "document", doc.id, self.data_dir / "uploads")

        verdict = sync_here.close(self.session, doc, item, take_back, self.folder)
        if verdict == "purge":
            return self._purge_document(doc, item)
        if verdict != "seal":
            return verdict
        self._settle(doc, True, sync_facts.closing(item))
        return "applied"

    def _purge_document(self, doc: Document, item: dict) -> str:
        self.session.execute(update(AuditLog).where(AuditLog.entity_type == "document", AuditLog.entity_id == doc.id)
                             .values(detail=None, payload={"private": True}))
        gone = doc.id
        purge_document(self.session, doc)
        sync_segments.mark_sealed(self.session)
        manager.log_action(self.session, "purged", "document", gone, payload={"private": True, **sync_facts.given_up(item)})
        self.marks.append(("document", item["sid"], None, ""))
        self.row = None
        return "applied"

    def _settled(self, row: Any, item: dict) -> tuple[bool, str] | None:
        """What `_privacy` says, or None while this notebook is locked and the item needs its key."""
        if self._shut(row, item):
            return None
        private, at = self._privacy(row, item)
        return None if self._needs_key(row, item, private) else (private, at)

    def _new_document(self, item: dict) -> Document:
        #: Made when it was made there; an older peer sends no created_at, so its first saved time stands in.
        #: Aware UTC, as `stamp()` writes it: the arrived mark is this time's iso and must read back the same.
        made = _when(item.get("created_at")) or _when(item.get("updated_at"))
        made = made.replace(tzinfo=timezone.utc) if made else None
        doc = Document(workspace_id=import_spaces.land(self.session, item), **({"created_at": made} if made else {}))
        self.session.add(doc)
        return doc

    def document(self, item: dict) -> str:
        local = self.names.local("document", item["sid"])
        self.row = doc = self.session.get(Document, local) if local is not None else None
        if item.get("withheld") is True:
            return self._close_document(item, doc)
        words = self._words(item)
        if words is None:
            return "waiting"
        settled = self._settled(doc, item)
        if settled is None:
            return "waiting"
        private, at = settled
        if not private:
            words = {k: _plain(v, vault.key() or b"") for k, v in words.items()}
        if self._mine_stays(doc, item):
            switched = self._settle(doc, private, at)
            clashed = not self._only_elsewhere("document", doc, item) and self._keep_theirs(doc, words)
            self._add_comments(doc, words)
            return "conflicts" if clashed else "applied" if switched else "same"
        created = doc is None
        if created:
            self.row = doc = self._new_document(item)
        else:
            self._settle(doc, private, at)
            self._keep_mine(doc, words, item["sid"])
            words, item = self._both_said(doc, words, item)
        self._write_document(doc, item, words)
        if created:
            sync_state.save_arrived(self.data_dir, "document", item["sid"], doc.id, sync_extras.mark(doc))
            self._log_switch("document", doc, at)
        manager.log_action(self.session, "created" if created else "edited", "document", doc.id, "from the other computer")
        return "applied"

    def _both_said(self, doc: Document, words: dict, item: dict) -> tuple[dict, dict]:
        """Their words with this notebook's comments added, saved a moment later when that changed them."""
        if item["sid"] in self.force:
            return words, item
        both = self._with_comments(words, sync_extras.document_state(self.session, doc, self.names))
        return (words, item) if both is words else (both, {**item, "updated_at": _a_moment_on(_when(item["updated_at"])).isoformat()})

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
        self.parents.append((doc.id, parent if isinstance(parent, str) and SID.fullmatch(parent) else None))
        self._links(doc, item.get("notes"))
        doc.updated_at = _when(item["updated_at"])
        self.session.flush()

    def _keep_mine(self, doc: Document, theirs: dict, sid: str) -> None:
        """This notebook's words, kept in the document's History before different ones replace them, and the log told
        so when they were written here since the last sync: they are nowhere else then.

        A private document's are kept as stored, sealed with this key already."""
        own = sync_extras.document_state(self.session, doc, self.names)
        key = vault.key() or b""
        same = [_plain(own[k], key) if key else own[k] for k in ("title", "content")] == [
            _plain(theirs[k], key) if key else theirs[k] for k in ("title", "content")]
        if not same:
            self.session.add(DocumentRevision(document_id=doc.id, title=own["title"] or "", content=own["content"] or "",
                                              source="edit", name=sync_here.MINE_BEFORE))
            if sid not in self.force:
                manager.log_action(self.session, "edited", "document", doc.id, sync_here.CLASHED)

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
                                          source="edit", name=sync_here.THEIRS_KEPT))
        return True

    @staticmethod
    def _with_comments(stands: dict, other: dict) -> dict:
        """The words of the copy that stands, with the comments only the other one had (`docthreads.together`)."""
        key = vault.key() or b""
        opened = [_plain(words[k] or "", key) for words in (stands, other) for k in ("content", "threads")]
        if None in opened:
            return stands
        text, threads = docthreads.together((opened[0], opened[1]), (opened[2], opened[3]))
        if (text, threads) == (opened[0], opened[1]):
            return stands
        sealed = any(crypto.is_encrypted(stands[k] or "") for k in ("title", "content", "threads"))
        return {**stands, **{k: crypto.encrypt(key, v) if sealed and v else v for k, v in (("content", text), ("threads", threads))}}

    def _add_comments(self, doc: Document, theirs: dict) -> None:
        own = sync_extras.document_state(self.session, doc, self.names)
        words, was = self._with_comments(own, theirs), doc.updated_at
        if words is not own:
            doc.content, doc.threads = words["content"], words["threads"]
            _hold_time(self.session, doc, _a_moment_on(was))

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

    def _close_board(self, item: dict) -> str:
        done = sync_segments.close_copy(self.session, self.me, self.peer, item, self.data_dir / "uploads", self.folder, self.ours)
        self.row = _find(self.session, self.me, item["sid"])
        return done

    def _new_board(self, item: dict) -> Entry:
        board = Entry(content="", client_key=KEY_PREFIX + item["sid"], is_board=True,
                      workspace_id=import_spaces.land(self.session, item))
        #: The day it was made on the other computer, not the day it arrived (a missing stamp keeps now).
        board.created_at = _when(item.get("created_at")) or board.created_at
        self.session.add(board)
        self.session.flush()
        return board

    def board(self, item: dict) -> str:
        self.row = board = _find(self.session, self.me, item["sid"])
        if item.get("withheld") is True:
            return self._close_board(item)
        opened = self._board_words(item)
        if opened is None:
            return "waiting"
        settled = self._settled(board, item)
        if settled is None:
            return "waiting"
        private, at = settled
        if self._mine_stays(board, item):
            return self._stays("board", board, item, private, at)
        created = board is None
        if not created and item["sid"] not in self.force and not self._keep_my_board(board, item, opened, private, at):
            return "waiting"
        if created:
            self.row = board = self._new_board(item)
        elif private and item.get("is_private"):  # sealed first, with its words in the log: written over, nothing switches
            self._settle(board, private, at)
        self._write_board(board, item, *opened)  # as it is there, then private or readable as it is to be here
        self._seal_board(board, private, at)
        if created:
            self._log_switch("entry", board, at)
        if private_space.is_private_space(self.session, board.workspace_id):
            self.session.commit()  # what is new there is sealed as it commits, which moves the board's time
            _hold_time(self.session, board, _when(item["updated_at"]))
        manager.log_action(self.session, "created" if created else "edited", "entry", board.id, "from the other computer")
        return "applied"

    def _stays(self, kind: str, row: Any, item: dict, private: bool, at: str) -> str:  # noqa: PLR0913
        """This notebook's later version stays, private or readable as the two agree."""
        switched = self._settle(row, private, at)
        return "conflicts" if not self._only_elsewhere(kind, row, item) else "applied" if switched else "same"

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
        manager.log_action(self.session, "created", "entry", copy.id, sync_here.CLASHED)
        self.boards_kept += 1
        return True

    @staticmethod
    def _face(words: tuple, item: dict) -> dict:
        """What the board shows, by note sid and in the clear, to tell two versions apart."""
        key = vault.key() or b""
        shown = sync_extras._portable_board({"canvas": words[0], "refs": item.get("refs") or {},
                                              "things": item.get("things")})  # noqa: SLF001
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
        idmap = {int(k): self._note_id(v) for k, v in refs.items() if k.isascii() and k.isdigit()}
        rows = sync_extras.folder_canvas(canvas)
        rows["objects"] = sync_refs.put(rows["objects"], item, self.peer, sync_refs.finder(self.session, self.names, self._note_id))
        export_folder._hang_canvas(self.session, board, rows,  # noqa: SLF001
                                   {k: v for k, v in idmap.items() if v is not None}, [], pointed=True)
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

    def remove_file(self, sid: str) -> str:
        local = self.names.local("file", sid)
        att = self.session.get(Attachment, local) if local is not None else None
        if att is not None:
            file_drop.after_commit(self.session, self.data_dir / "uploads" / att.stored_name)
            self.session.delete(att)
            manager.log_action(self.session, "edited", "entry", att.entry_id, f"a file removed on the other computer: {att.filename}")
        if not sid.startswith(f"{self.me}:"):
            self.marks.append(("file", sid, None, ""))
        return "same"


def _a_moment_on(at: datetime) -> datetime:
    """The time of a document that took the other copy's comments: later than both, for a private one is told by its
    time alone (`sync_extras.item_hash`), and the other computer has yet to take them."""
    return clock.aware_utc(at) + timedelta(milliseconds=1)


def _gone_files(data_dir: Path, me: str, peer: str, lines: list[dict]) -> list[str]:
    """Files removed on the other computer: ones that came from there, or of this notebook's it had listed."""
    listed = {x["sid"] for x in lines if x["kind"] == "file"}
    came = [s for s in sync_state.arrived(data_dir).get("file", {}) if s.startswith(f"{peer}:")]
    seen = sync_state.peer(data_dir, peer).get("seen_files") or []
    return [s for s in came + [s for s in seen if isinstance(s, str)] if s not in listed]


def _apply_kind(session: Session, link: Any, apply: Apply, kind: str, sids: list[str], report: dict, base: Base) -> None:  # noqa: PLR0913
    for start in range(0, len(sids), sync_extras.MAX_ITEMS):
        try:
            for item in link.items(kind, sids[start:start + sync_extras.MAX_ITEMS], apply.me):
                if not (isinstance(item, dict) and item.get("kind") == kind and item.get("sid") in sids):
                    continue
                apply.ours = base.changed(kind, item["sid"])
                said: list = [None]

                def one(item: dict = item, said: list = said) -> str:
                    outcome = getattr(apply, kind)(item)
                    said[0] = base.told(kind, item)
                    return outcome

                outcome = apply.commit(one, report)
                if outcome != "damaged":  # settled once it is written: what a full disk refused is asked for again
                    base.settle(kind, item, outcome, apply.ours, apply.row, said[0])
        finally:
            apply.flush()
            base.save()


def _remove_files(apply: Apply, gone: list[str], report: dict) -> list[str]:
    """Those that could not be removed, to be named again at the next sync, or they would never go."""
    return [sid for sid in gone if apply.commit(partial(apply.remove_file, sid), report) != "same"]


def _apply_files(session: Session, link: Any, apply: Apply, sids: list[str], report: dict) -> None:
    for start in range(0, len(sids), sync_extras.MAX_ITEMS):
        for item in link.items("file", sids[start:start + sync_extras.MAX_ITEMS], apply.me):
            if isinstance(item, dict) and item.get("sid") in sids:
                known = apply._note_id(item.get("note")) is not None  # noqa: SLF001
                data = link.file(item["sid"], apply.me) if known else None
                apply.commit(partial(apply.file, item, data), report)
        apply.flush()


def pull_extras(
    session: Session, data_dir: Path, link: Any, me: str, both: sync_keys.Keys | None, report: dict[str, int]
) -> None:
    """Documents, boards, files and the links between notes from the paired computer. `report` is counted up by outcome
    as they land, so a pull cut off part way still says what came; `damaged` is what could not be read."""
    peer = link.name
    answer = link.manifest(me)
    lines = checked(answer, peer)
    left_out = len(answer["items"]) - len(lines)
    apply = Apply(session, data_dir, me, peer, both)
    apply.folder = bool(getattr(link, "withdraws", False))
    if sync_state.take_restored(data_dir):
        with impersonate_workspace(session, ""):
            for kind in sync_kinds.KINDS:
                sync_rows.forget_lost(session, data_dir, apply.names, kind)
    report["damaged"] += left_out
    base = Base(session, data_dir, me, peer)
    try:
        with events.acting_as(f"sync:{peer}"), including_binned(session), impersonate_workspace(session, ""):
            wanted, apply.force = base.wanted(lines)
            for kind in ("document", "board"):
                _apply_kind(session, link, apply, kind, wanted[kind], report, base)
                if kind == "document":
                    apply.link_parents()
            _apply_files(session, link, apply, wanted["file"][:MAX_FILES], report)
            # A line left out may name a file that is still there.
            gone = [] if answer.get("behind") is True or left_out else _gone_files(data_dir, me, peer, lines)
            kept = _remove_files(apply, gone, report)
            links = sync_links.pull(session, me, answer.get("links"), both)
            places = sync_state.peer(data_dir, peer).get("spaces")
            places = dict(places) if isinstance(places, dict) else {}
            moved, not_read = sync_spaces.pull(session, apply.names, answer.get("spaces"), places)
            report["applied"] += moved
            report["damaged"] += links["damaged"] + not_read
            sync_state.save_peer(data_dir, peer, spaces=places)
            for kind in sync_kinds.KINDS:
                for outcome, count in sync_rows.pull(session, data_dir, apply.names, peer, answer.get(kind.name), kind, link).items():
                    report[outcome] += count
            apply.link_nodes(base)
    finally:
        apply.flush()
    sync_segments.scrub_sealed(session)
    own = sorted(sid for sid in [*kept, *(x["sid"] for x in lines if x["kind"] == "file")] if sid.startswith(f"{me}:"))
    sync_state.save_peer(data_dir, peer, seen_files=own)
    base.done()
    with events.acting_as(f"sync:{peer}"), including_binned(session), impersonate_workspace(session, ""):
        sync_bytes.pull(session, data_dir, apply.names, link, answer)
    report["conflicts"] += apply.boards_kept
    report["waiting"] += links["waiting"]
    report["links"] += links["links"]
