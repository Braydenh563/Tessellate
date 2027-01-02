"""Looking inside a backup, and taking one thing out of it (L-general-4644).

A backup could only replace everything. Here its notebook is opened beside the live one, what it has
that is gone, in the bin or different now is listed, and what was asked for is brought in by the
notebook folder's own writer (`export_folder.write`), so a note comes with its files, reminders,
links and the pictures its words show. Nothing else in the notebook is touched, and what a brought
back text replaces goes to that note's or document's history first.

**A copy of the copy is opened.** An old backup lacks what later versions added, so it is brought up
to date as a restore's is; the backup file itself is only read.

What the folder does not carry (contacts, goals), what a board shows, and how each kind reads are `entry/backup_rows.py`'s.

What private notes hold stays theirs: with them locked, a note private now, or in a private space, is
counted and never named, even in a backup from before it was made private.
"""

from __future__ import annotations

import json
import shutil
import tempfile
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import DatabaseError

from tessellate.core import backup, backup_files, crypto, sealed_files, start_check, undo_bin, vault, zipread
from tessellate.core.backup_read import readable
from tessellate.core.database import Attachment, Contact, Document, Entry, MediaUpload, Recording, Space
from tessellate.core.database_manager import DatabaseManager
from tessellate.entry import backup_rows, export_folder, folder_files, import_files, manager, manager_text
from tessellate.entry.bin import including_binned
from tessellate.entry.import_types import Imported, ReadResult
from tessellate.entry.rows import _row, day_of
from tessellate.repo import content as content_repo
from tessellate.repo import documents as document_repo

#: Rows the list sends, and the characters of their words between them, which its search and Read use; the rest are counted.
MOST = 2000
MOST_WORDS = 4_000_000
#: In the order the list shows them.
WHYS = ("gone", "bin", "changed")


class CannotRead(ValueError):
    """The backup is damaged, or not a notebook."""


class FromNewer(CannotRead):
    """The backup is whole, and from a later release that keeps its words where this one cannot find them."""


class Stored:
    """A sealed file of the backup's, its plain bytes read when it is written (`zipread.steps`)."""

    def __init__(self, path: Path) -> None:
        self._path, self._size = path, sealed_files.plain_size(path)
        next(self.steps(), b"")  # one that will not open is known before anything is made

    def __len__(self) -> int:
        return self._size

    def steps(self) -> Iterator[bytes]:
        return sealed_files.iter_plain(self._path)


@dataclass
class Item:
    """One thing the backup has that the notebook does not, or not like this."""

    key: str
    kind: str
    title: str
    snippet: str
    why: str
    missing: int  # files a note here has lost
    row: object  # the backup's
    here: int | None  # its id in the notebook now
    version: int | None = None  # what its history keeps of the words it replaced
    files: tuple[int, ...] = ()  # the attachments that came back to a note here
    words: str = ""  # all of it, for the search and Read
    canvas: dict | None = None  # what a board that is different now shows in the backup
    more: dict = field(default_factory=dict)  # what the undo of one put to its old words needs

    def done(self) -> dict:
        """What the undo needs: where it is now, and what coming back changed there."""
        return {"kind": self.kind, "id": self.here, "why": self.why, "version": self.version, "files": list(self.files), **self.more}

    def out(self) -> dict:
        return {name: getattr(self, name) for name in ("key", "kind", "title", "snippet", "why", "missing", "words")}


class Copy:
    """A backup's notebook, open beside the live one for the length of a request."""

    def __init__(self, session, then, path: Path, plain: Path, data_dir: Path) -> None:  # noqa: ANN001
        self.now, self.then, self.data_dir = session, then, data_dir
        self.files = backup_files.sources(path, plain, data_dir)[0]
        self.shut = self._shut()
        self.private = self.lost = 0
        self.items: list[Item] = []
        #: The backup's note ids by what they are here, for links and cards; and its documents'.
        self.idmap: dict[int, int] = {}
        self.docmap: dict[int, int] = {}

    def _shut(self) -> set[str]:
        """The spaces this caller may not see into: closed here, or private in the backup and since deleted."""
        shut = set(self.now.info.get("sealed_workspaces") or ())
        here = set(self.now.scalars(select(Space.id)))
        private = set(self.then.scalars(select(Space.id).where(Space.is_private.is_(True))))
        return shut | private if vault.key() is None else shut | (private - here if shut else set())

    # --- what is different ------------------------------------------------------

    def look(self) -> "Copy":
        self._notes()
        self._documents()
        self._pictures()
        self._recordings()
        for kind in backup_rows.KINDS:
            self._rows(kind)
        self.items.sort(key=lambda item: WHYS.index(item.why))
        return self

    def contact_here(self, row) -> int | None:  # noqa: ANN001
        """The id a contact of the backup's has here, None when it is gone."""
        with including_binned(self.now):
            found = self._both(Contact)[1].of(row)
        return None if found is None else found.id

    def _both(self, model, *columns: str) -> "tuple[list, _Here]":  # noqa: ANN001
        """The backup's rows and the notebook's, read past every space's filter: a row in another
        space is here, not gone."""
        table = model.__table__
        wanted = select(*(table.c[name] for name in ("id", "created_at", "workspace_id", *columns) if name in table.c))
        rows = list(self.then.execute(wanted.order_by(table.c.created_at.desc(), table.c.id.desc())))
        return rows, _Here(list(self.now.execute(wanted)), rows)

    def _held(self, folder: str, name: str) -> bool:
        return f"{folder}/{name}" in self.files or (self.data_dir / folder / name).is_file()

    def _notes(self) -> None:
        rows, here = self._both(Entry, "content", "is_private", "is_board", "is_deleted", "is_draft")
        had, has = self._attached(self.then), self._attached(self.now)
        for row in rows:
            live = here.of(row)
            if live is not None and not live.is_deleted:
                self.idmap[row.id] = live.id
        for row in rows:
            live = here.of(row)
            if not (row.is_deleted or row.is_draft):
                lost = 0 if live is None else len(set(had.get(row.id, ())) - set(has.get(live.id, ())))
                self._note_item(row, live, lost)

    def _note_item(self, row, live, lost: int) -> None:  # noqa: ANN001
        text, now = _words(row), "" if live is None else _words(live)
        if text is None or now is None or self._hidden(row, live):
            self.private += 1
            return
        shown = backup_rows.canvas(self.then, row.id) if row.is_board else {}
        moved = bool(row.is_board) and live is not None and not backup_rows.same_canvas(
            backup_rows.canvas_here(shown, self.idmap), backup_rows.canvas(self.now, live.id))
        why = _why(live, live is not None and live.is_deleted, bool(lost) or moved or text != now)
        if why:
            item = self._add("board" if row.is_board else "note", row, live, why, text, lost)
            if shown:
                item.words = f"{text}\n\n{backup_rows.canvas_words(shown)}".strip()
                item.canvas = shown if moved else None

    def _attached(self, session) -> dict[int, list[str]]:  # noqa: ANN001
        """The names of the files on each note, the ones whose bytes there still are."""
        table = Attachment.__table__
        out: dict[int, list[str]] = {}
        for entry_id, name, stored in session.execute(select(table.c.entry_id, table.c.filename, table.c.stored_name)):
            if session is self.now or self._held("uploads", stored):
                out.setdefault(entry_id, []).append(name)
        return out

    def _documents(self) -> None:
        rows, here = self._both(Document, "title", "content", "deleted_at")
        for row in rows:
            live = here.of(row)
            if live is not None:
                self.docmap[row.id] = live.id
            if row.deleted_at is not None:
                continue
            if self._hidden(row, live):
                self.private += 1
                continue
            changed = live is not None and (row.title, row.content) != (live.title, live.content)
            why = _why(live, live is not None and live.deleted_at is not None, changed)
            if why:
                self._add("document", row, live, why, row.content or "", title=row.title)

    def _pictures(self) -> None:
        rows, _here = self._both(MediaUpload, "filename", "original_name", "in_private_note")
        here, binned = self._pictures_here(), self._binned_pictures()
        for row in rows:
            if row.filename in here:
                continue
            if (row.in_private_note and vault.key() is None) or row.workspace_id in self.shut:
                self.private += 1
            elif row.filename in binned:
                self._add("picture", row, None, "bin", "", title=row.original_name)
            elif self._held("media", row.filename):
                self._add("picture", row, None, "gone", "", title=row.original_name)
            else:
                self.lost += 1

    def _pictures_here(self) -> dict[str, int]:
        """The Library's own, by stored name; one whose file is lost is not here."""
        table = MediaUpload.__table__
        return {name: at for at, name in self.now.execute(select(table.c.id, table.c.filename))
                if (self.data_dir / "media" / name).is_file()}

    def _binned_pictures(self) -> dict[str, str]:
        """The bin's token for each deleted picture, by its stored name."""
        return {s.payload["row"].get("filename"): s.token for s in undo_bin.stashes(self.data_dir)
                if s.kind == "media" and s.payload.get("row")}

    def _recordings(self) -> None:
        rows, here = self._both(Recording, "title", "filename", "deleted_at")
        for row in rows:
            live = here.of(row)
            if row.deleted_at is not None:
                continue
            why = _why(live, live is not None and live.deleted_at is not None, False)
            if why and self._hidden(row, live):
                self.private += 1
            elif why == "gone" and not self._held("recordings", row.filename):
                self.lost += 1
            elif why:
                self._add("recording", row, live, why, "", title=row.title or "Recording")

    def _rows(self, kind: str) -> None:
        """A kind that is rows alone: chats, links, contacts, goals and lists, reminders on no note."""
        has = backup_rows.KINDS[kind]
        rows = backup_rows.rows(self.then, kind)
        with including_binned(self.now):
            here = _Here(list(self.now.scalars(select(has.model))), rows)
        for row in rows:
            live = here.of(row)
            if self._hidden(row, live) or (vault.key() is None and getattr(row, "is_private", False)):
                self.private += 1
                continue
            binned = live is not None and getattr(live, "deleted_at", None) is not None
            why = _why(live, binned, live is not None and has.differs(self, row, live))
            if why:
                words = has.words(self.then, row)
                self._add(kind, row, live, why, words, title=has.title(row))

    def _hidden(self, row, live) -> bool:  # noqa: ANN001
        if any(getattr(one, "workspace_id", None) in self.shut for one in (row, live)):
            return True
        return vault.key() is None and bool(live is not None and getattr(live, "is_private", False))

    def _add(self, kind, row, live, why, text, missing=0, title=None) -> Item:  # noqa: ANN001
        name = title or manager_text.display_title(text)
        body = manager_text.preview(text, 200)
        item = Item(f"{kind}:{row.id}", kind, name, body.removeprefix(name).strip()[:140], why, missing,
                    row, None if live is None else live.id, words=text)
        self.items.append(item)
        return item

    # --- what comes back --------------------------------------------------------

    def bring(self, items: list[Item], uploads_dir: Path, unbin: Callable[[str], object], put_canvas: Callable) -> None:
        """Bring `items` in, and the pictures their words show. `unbin` puts a deleted picture back by its
        token in the bin, `put_canvas` a board to what it showed, with its history. What is gone comes first: a full disk refuses before a word here is changed."""
        mend = {item.row.id: item for item in items if item.missing}
        result, notes, binned = self._gone(items, mend)
        folder_files.room_for(result.extra, list(notes.values()))
        for token in binned:
            unbin(token)
        self.idmap = export_folder.write(self.now, result, uploads_dir, known=self.idmap)["idmap"]
        spaces: dict = {}
        for item in items:
            make = getattr(backup_rows.KINDS.get(item.kind), "make", None)
            if item.here is not None:
                self._here_again(item, put_canvas)
            elif make is not None:
                item.here = make(self, item.row, export_folder.folder_rest.space_names(self.then), spaces)
        had = self._files_of(mend.values())
        import_files.put_back(self.now, {at: item.here for at, item in mend.items()}, notes.items(), uploads_dir, [])
        for at, came in self._files_of(mend.values()).items():
            mend[at].files = tuple(sorted(came - had[at]))
        self._find_again(items)
        backup_rows.link_again(self, [item for item in items if item.kind == "contact" and item.here is not None])

    def _gone(self, items: list[Item], mend: dict[int, Item]) -> tuple[ReadResult, dict, list[str]]:
        """What is not here, as a folder import's records; each note of the backup that is asked for, by its id; and
        the bin's tokens of the pictures it holds."""
        related = export_folder._related(self.then)
        gone = {kind: {item.row.id for item in items if item.kind == kind and item.why == "gone"}
                for kind in ("note", "board", "document", "recording", *backup_rows.KINDS)}
        notes = {entry.id: self._note(entry, related) for entry in self.then.scalars(
            select(Entry).where(Entry.id.in_(gone["note"] | gone["board"] | set(mend))))}
        documents = list(self.then.scalars(select(Document).where(Document.id.in_(gone["document"]))))
        takes = self.then.scalars(select(Recording).where(Recording.id.in_(gone["recording"])))
        media, binned = self._media(_shown(items, notes.values()), related.spaces)
        return ReadResult(notes=[note for at, note in notes.items() if at not in mend], extra={
            "documents": [export_folder.document_record(document, related) for document in documents],
            "media": media,
            "recordings": [self._file(row, "recordings", related.spaces, note=row.entry_id, source=row.source_id) for row in takes],
            **backup_rows.records(self.then, gone, related.spaces), "docmap": self.docmap,
        }), notes, binned

    def _files_of(self, items: Iterable[Item]) -> dict[int, set[int]]:
        """The ids of the attachments on each note here, by the backup's id of the note."""
        table = Attachment.__table__
        return {item.row.id: set(self.now.scalars(select(table.c.id).where(table.c.entry_id == item.here))) for item in items}

    def _here_again(self, item: Item, put_canvas: Callable) -> None:
        """Out of the bin, and to its old words; the ones it had stay in its history, or go with the answer."""
        if item.why == "bin":
            content_repo.restore(self.now, item.kind, item.here)
        kind = backup_rows.KINDS.get(item.kind)
        if kind is not None:
            if item.why == "changed":
                item.more = kind.back(self, item.row, self.now.get(kind.model, item.here))
        elif item.kind == "document":
            old, live = item.row, document_repo.get_any(self.now, item.here)
            if (old.title, old.content) != (live.title, live.content):
                document_repo.record_revision(self.now, live, "restore", old.content, quiet_seconds=0, keep=document_repo.MAX_REVISIONS)
                item.version = document_repo.revisions(self.now, live.id)[0].id
                live.title, live.content, live.updated_at = old.title, old.content, manager.utcnow()
        elif item.kind in ("note", "board"):
            old, live = _words(item.row), self.now.get(Entry, item.here)
            if old != _words(live):
                item.version = manager.record_revision(self.now, live).id
                manager.update_entry(self.now, live, content=old)
            if item.canvas is not None and item.why == "changed":
                item.more = {"canvas": put_canvas(self.now, item.here, backup_rows.canvas_here(item.canvas, self.idmap))}
        self.now.commit()

    def _find_again(self, items: list[Item]) -> None:
        """The id each new one was given, for the undo."""
        models = {"note": Entry, "board": Entry, "document": Document, "recording": Recording,
                  **{name: kind.model for name, kind in backup_rows.KINDS.items()}}
        pictures = self._pictures_here()
        for item in items:
            if item.kind == "picture":
                item.here = pictures.get(item.row.filename)
            elif item.here is None:
                columns = ("content",) if item.kind in ("note", "board", "document") else ()
                found = self._both(models[item.kind], *columns)[1].of(item.row)
                item.here = None if found is None else found.id

    def _note(self, entry, related) -> Imported:  # noqa: ANN001
        record = export_folder.note_record(entry, related, self.data_dir / "uploads")
        if entry.is_board:
            record["canvas"] = export_folder.board_canvas(self.then, entry.id)
        files = {}
        for attachment, name in zip(related.attachments.get(entry.id, []), (a["file"] for a in record["attachments"])):
            at = self._at("uploads", attachment.stored_name)
            if at is not None:
                files[name] = at
        return Imported(key=str(entry.id), title="", body=record["content"], created=entry.created_at, record=record, files=files)

    def _media(self, names: set[str], spaces: dict) -> tuple[list[dict], list[str]]:
        """The pictures under these names that are not here: the backup's, and the bin's tokens of the ones it has."""
        here, binned, categories = self._pictures_here(), self._binned_pictures(), folder_files._category_names(self.then)
        out, tokens = [], []
        for row in self.then.scalars(select(MediaUpload).where(MediaUpload.filename.in_(names - set(here)))):
            if row.filename in binned:
                tokens.append(binned[row.filename])
            else:
                out.append(self._file(row, "media", spaces, category=categories.get(row.category_id)))
        return [record for record in out if record["data"] is not None], tokens

    def _file(self, row, folder: str, spaces: dict, **more) -> dict:  # noqa: ANN001
        return {"id": row.id, **_row(row, folder_files._LEFT), **more, "space": spaces.get(row.workspace_id),
                "data": self._at(folder, row.filename)}

    def _at(self, folder: str, name: str) -> Stored | zipread.Loose | None:
        """The file as the backup has it, or as it is here; None when it is nowhere or will not open."""
        kept = self.files.get(f"{folder}/{name}")
        path = kept[0] if kept else self.data_dir / folder / name
        try:
            return Stored(path) if sealed_files.is_sealed(path) else zipread.Loose(str(path), path.stat().st_size)
        except (OSError, sealed_files.SealedError):
            return None


class _Here:
    """The notebook's own rows, and which of them is a given one of the backup's."""

    def __init__(self, rows: list, then: list) -> None:
        self.by_id = {row.id: row for row in rows}
        born = {row.id: day_of(row.created_at) for row in then}
        #: Rows the backup's ids do not name: one of these may have been brought back under a new id.
        self.others: dict = {}
        for row in rows:
            if born.get(row.id) != day_of(row.created_at):
                self.others.setdefault(day_of(row.created_at), []).append(row)

    def of(self, row):  # noqa: ANN001, ANN201
        """The same id made at the same moment; else the only other row made then, or the one with its words."""
        live, moment = self.by_id.get(row.id), day_of(row.created_at)
        if live is not None and day_of(live.created_at) == moment:
            return live
        others = self.others.get(moment, [])
        same = [one for one in others if getattr(one, "content", "") == getattr(row, "content", "")]
        return same[0] if same else others[0] if len(others) == 1 else None


def _why(live, binned: bool, changed: bool) -> str:  # noqa: ANN001
    if live is None:
        return "gone"
    return "bin" if binned else "changed" if changed else ""


def _words(row) -> str | None:  # noqa: ANN001
    """A note's text, or None while it is private and locked, or sealed with a key that is not this one's."""
    text, key = row.content or "", vault.key()
    if not crypto.is_encrypted(text):
        return text
    try:
        return crypto.decrypt(key, text) if key is not None else None
    except crypto.DecryptionError:
        return None


def _text(item: Item) -> str | None:
    if item.kind in ("note", "board"):
        return _words(item.row)
    return item.row.content if item.kind == "document" else None


def _shown(items: list[Item], notes: Iterable) -> set[str]:
    """The pictures asked for, the ones the words show, and what a board's canvas shows, which is not in its words."""
    names = {item.row.filename for item in items if item.kind == "picture"}
    for text in [*map(_text, items), *(json.dumps(note.record.get("canvas") or "") for note in notes)]:
        names |= _pictures_in(text)
    return names


def _pictures_in(text: str | None) -> set[str]:
    return set(manager_text.MEDIA_NAME_RE.findall(text or ""))


@contextmanager
def _every_space(session) -> Iterator[None]:  # noqa: ANN001
    """The whole notebook, whichever space the settings were opened in: each thing goes back to its own."""
    kept = {name: session.info.pop(name) for name in ("workspace_id", "hidden_workspaces") if name in session.info}
    session.info["workspace_id"] = "all"
    try:
        yield
    finally:
        session.info.pop("workspace_id", None)
        session.info.update(kept)


@contextmanager
def opened(session, name: str, data_dir: Path) -> Iterator[Copy]:  # noqa: ANN001
    """The backup `name`, looked through. `FileNotFoundError` when there is none, `CannotRead` when it is damaged."""
    path = backup.backup_path(name, data_dir)
    if path is None or not path.is_file():
        raise FileNotFoundError("That backup could not be found.")
    with tempfile.TemporaryDirectory(prefix="tessellate_backup_inside_") as folder, _every_space(session):
        plain = Path(folder) / "notebook.db"
        try:
            with readable(path) as source:
                shutil.copyfile(source, plain)
            backup.verify_copy(plain)
            notebook = DatabaseManager(plain)
        except start_check.CannotOpenError as exc:
            raise FromNewer(name) from exc
        except (OSError, DatabaseError, ValueError) as exc:
            raise CannotRead(name) from exc
        try:
            with notebook.session() as then:
                yield Copy(session, then, path, plain, data_dir).look()
        finally:
            notebook.engine.dispose()


def look(session, name: str, data_dir: Path) -> dict:  # noqa: ANN001
    with opened(session, name, data_dir) as copy:
        listed, room = [], MOST_WORDS
        for item in copy.items[:MOST]:
            room -= len(item.words)
            if room < 0:
                break
            listed.append(item.out())
        return {"items": listed, "more": len(copy.items) - len(listed), "private": copy.private, "lost": copy.lost}


def bring_back(session, name: str, keys: Iterable[str], data_dir: Path, unbin: Callable[[str], object], put_canvas: Callable) -> list[dict]:  # noqa: ANN001
    """Bring those things in: each one as `Item.done` tells it."""
    asked = set(keys)
    with opened(session, name, data_dir) as copy:
        items = [item for item in copy.items if item.key in asked]
        if items:
            copy.bring(items, data_dir / "uploads", unbin, put_canvas)
        return [item.done() for item in items if item.here]
