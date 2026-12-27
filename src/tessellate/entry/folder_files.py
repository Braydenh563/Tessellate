"""What the Library keeps, in the notebook folder (L-general-4627).

    media/<name>, media/<name>.json            a picture, PDF or video and its record
    attachments/<name>                         a note's attached file (`export_folder` writes and reads them)
    recordings/<name>, recordings/<name>.json  a recording and its transcript
    bookmarks.json                             saved links, and what each is kept with

The folder was notes, documents, boards and chats, so a document came back with dead
pictures. In the folder a file is called by its own name, once (`vault_export.Shelf`), and its record holds the
name it is stored by. That one comes back on the way in: it is random, so it is free in any other notebook, and every
`/media/<name>` in a note, a document or a board still finds it.
Hung off `folder_rest`, which `export_folder` writes and reads through.

The tables below say what the folder does with every table there is; a test fails when a
new one is in none of them.
"""

from __future__ import annotations

import errno
import json
import os
import re
import shutil
import tempfile
import zipfile
from pathlib import Path
from typing import NamedTuple
from urllib.parse import quote, unquote

from sqlalchemy import func, select

from tessellate.core import database, deps, file_drop, picture_kinds, sealed_files, vault, zipread
from tessellate.core.database import Bookmark, DocumentBookmark, EntryBookmark, MediaUpload, Recording
from tessellate.entry import manager_text, vault_export
from tessellate.entry.bin import including_binned
from tessellate.entry.import_spaces import place_in
from tessellate.entry.rows import _json, _keep_updated, _parsed, _restore, _row, back_from_bin, day_of, live_first

MEDIA = "media/"
ATTACHMENTS = "attachments/"
RECORDINGS = "recordings/"
BOOKMARKS = "bookmarks.json"
#: Every file here is held to this alone, not to an import's 200 MB: it is copied, never held.
MAX_FILE_BYTES = 2 * 1024 * 1024 * 1024

CARRIED = {
    "spaces", "categories", "entry_categories", "note_groups", "note_group_members", "entries", "entry_links",
    "attachments", "conversations", "bookmarks", "entry_bookmarks", "document_bookmarks", "reminders", "documents",
    "document_links", "whiteboard_nodes", "whiteboard_sketches", "whiteboard_objects", "media_uploads", "recordings",
    "promise_marks",
}


class Left(NamedTuple):
    """One kind of thing the folder does not hold, and what the manifest and the toast call it."""

    table: str
    words: str


#: A backup holds all of these; the folder says how many of each it does not.
LEFT_OUT = (
    Left("entry_revisions", "earlier versions of notes"),
    Left("document_revisions", "earlier versions of documents"),
    Left("document_ai_edits", "AI edits of documents"),
    Left("contacts", "contacts"),
    Left("goals", "goals and lists"),
    Left("review_cards", "review cards"),
    Left("board_library_items", "board library items"),
    Left("user_preferences", "things the notebook learned"),
    Left("ask_turns", "past questions"),
    Left("document_ask_turns", "past questions about documents"),
    Left("page_reads", "pages read from files"),
    Left("binned_readings", "readings in the bin"),
    Left("note_types", "kinds of note"),
    Left("relation_types", "kinds of link"),
    Left("citation_styles", "added citation styles"),
)
WORKED_OUT = {
    "users": "this install's password", "vault": "this install's key", "web_pages": "a week's cache",
    "entities": "read from the notes", "entity_mentions": "read from the notes", "entry_properties": "read from the notes",
    "entry_dates": "read from the notes", "embeddings": "worked out", "chunk_vectors": "worked out", "document_vectors": "worked out",
    "embeddings_staged": "worked out", "note_scores": "worked out", "derived_facts": "worked out", "tensions": "worked out",
    "night_runs": "a log", "entry_opens": "a log", "job_runs": "a log", "job_run_log": "a log", "activity_runs": "a log",
    "jobs": "this install's queue", "audit_log": "a log", "stays_home": "this install's sync",
    "board_libraries": "counted as its items", "board_library_marks": "favourites of built-in items",
    "contact_interactions": "counted as its contact", "contact_notes": "counted as its contact", "contact_relations": "counted as its contact",
    "goal_items": "counted as its goal", "goal_notes": "counted as its goal", "goal_links": "counted as its goal",
}

STORED_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,139}")
_UPWARD = re.compile(r"(?:\.\./)+media/([A-Za-z0-9._~%-]+)")
#: The shape of every name the app stores a file by: the only one a record may ask for that is not its member's own.
_MINTED = re.compile(r"[0-9a-f]{32}\.[a-z0-9]{1,12}")
_LEFT = {"id", "workspace_id", "category_id", "entry_id", "source_id"}
_SOUND = {".webm": "audio/webm", ".ogg": "audio/ogg", ".m4a": "audio/mp4", ".wav": "audio/wav"}


def _where(folder: str) -> Path:
    return deps.get_config().data_dir / folder.rstrip("/")


# --- the words -------------------------------------------------------------------


def pointed(text: str, base: str, names: dict[str, str]) -> str:
    """The reading copy's words, each `/media/<stored>` the folder holds made an address from `base`, by its name there."""
    up = "../" * base.count("/")
    return manager_text.MEDIA_NAME_RE.sub(lambda m: f"{up}{MEDIA}{quote(names[m[1]])}" if m[1] in names else m[0], text)


def addressed(text: str, stored: dict[str, str] | None = None) -> str:
    """The way back, for a page with no sidecar: `../../media/<name>` is the app's `/media/<stored>`."""
    def swap(match: re.Match) -> str:
        name = unquote(match[1])
        found = (stored or {}).get(name) or (name if STORED_NAME.fullmatch(name) else None)
        return f"/{MEDIA}{found}" if found else match[0]

    return _UPWARD.sub(swap, text)


# --- out -------------------------------------------------------------------------


class Kept(NamedTuple):
    """What goes into the folder, and how many private ones stay behind."""

    media: list
    recordings: list
    bookmarks: list
    held_back: int


def shelved(rows: Kept, shelf: vault_export.Shelf, digest) -> dict[str, str]:  # noqa: ANN001
    """Each picture's place on the shelf: its stored name to what the folder calls it. `digest(path)` tells twins."""
    names = {}
    #: A file's record is its name and `.json`, which can be another file's own name. The `.json` files are placed last, the
    #: shorter first, and each record's name is taken as its file is placed: neither is written over the other.
    for row in sorted(rows.media, key=lambda row: len(row.original_name or "") if row.filename.endswith(".json") else 0):
        stored = Path(row.filename).name
        #: A name the app did not make cannot be asked for again on the way in, so it stays the file's.
        own = vault_export.file_name(row.original_name or stored, os.path.splitext(stored)[1]) if _MINTED.fullmatch(stored) else stored
        member, _new = shelf.place(MEDIA, own, lambda path=_where(MEDIA) / stored: digest(path))
        names[row.filename] = member[len(MEDIA):]
        shelf.reserve([f"{names[row.filename]}.json"])
    return names


def kept(session, spaces: dict, gone: set[int], leave_private: bool) -> Kept:  # noqa: ANN001
    """The rows to write. A picture a private note shows goes out only with that note: never while it is
    locked, and not when the person left private notes out."""
    def stays(row) -> bool:  # noqa: ANN001
        if leave_private and ((spaces.get(row.workspace_id) or {}).get("is_private") or getattr(row, "entry_id", None) in gone):
            return True
        return bool(getattr(row, "in_private_note", False)) and (leave_private or vault.key() is None)

    linked = set(session.scalars(select(EntryBookmark.bookmark_id).where(EntryBookmark.entry_id.in_(gone)))) if gone else set()
    with including_binned(session):
        rows = [list(session.scalars(select(model).order_by(model.id))) for model in (MediaUpload, Recording, Bookmark)]
    out = [[row for row in found if not stays(row)] for found in rows]
    out[2] = [row for row in out[2] if row.id not in linked]
    return Kept(*out, held_back=sum(map(len, rows)) - sum(map(len, out)))


def take_note_files(session, entry: database.Entry, text: str, archive: zipfile.ZipFile, taken: set[str], base: str) -> str:  # noqa: ANN001
    """The note's pictures and attached files into the zip, and its words pointed at them from
    `base`, the note's own path (L-general-4798).
    A file that does not open (a private one, the vault locked) is left, and its address with it."""
    data, up = deps.get_config().data_dir, "../" * base.count("/")
    for name in set(manager_text.MEDIA_NAME_RE.findall(text)):
        member = f"media/{name}"
        if member in taken or copy_plain(archive, data / "media" / name, member):
            taken.add(member)
    held = (m.removeprefix("media/") for m in taken if m.startswith("media/"))
    text = pointed(text, base, {name: name for name in held})
    links = []
    for row in session.scalars(select(database.Attachment).where(database.Attachment.entry_id == entry.id).order_by(database.Attachment.id)):
        #: A private note's file keeps its stored name: the real one says what it is about.
        shown = row.stored_name if entry.is_private else re.sub(r"[^\w.-]+", "-", row.filename).strip("-.") or row.stored_name
        member = f"attachments/{row.id}-{shown}"
        if copy_plain(archive, deps.get_config().uploads_dir / row.stored_name, member):
            links.append(f"- [{shown}]({up}{member})")
    return f"{text}\nFiles:\n" + "\n".join(links) + "\n" if links else text


def _category_names(session) -> dict:  # noqa: ANN001
    return {c.id: c.name for c in session.scalars(select(database.Category))}


def copy_plain(archive: zipfile.ZipFile, path: Path, member: str) -> bool:
    """The file's plain bytes into the zip, a step at a time. False when it is gone or does not open."""
    if not path.is_file():
        return False
    if not sealed_files.is_sealed(path):
        archive.write(path, member)
        return True
    try:
        steps = sealed_files.iter_plain(path)
        first = next(steps, b"")  # opened before the member is begun: a file that will not open leaves none
    except sealed_files.SealedError:
        return False
    with archive.open(member, "w", force_zip64=True) as out:
        out.write(first)
        for step in steps:
            out.write(step)
    return True


def _files_out(archive: zipfile.ZipFile, folder: str, records: list[dict], missing: list[str], names: dict[str, str]) -> int:
    """`names`: what the folder calls a file, when not by its stored name. Twins share one, and the first one's record
    holds the others under `also`."""
    together: dict[str, list[dict]] = {}
    for record in records:
        together.setdefault(f"{folder}{names.get(record['filename'], record['filename'])}", []).append(record)
    for member, (first, *twins) in together.items():
        archive.writestr(f"{member}.json", json.dumps({**first, "also": twins} if twins else first, ensure_ascii=False, indent=1))
        if not copy_plain(archive, _where(folder) / Path(first["filename"]).name, member):
            missing.append(member)
    return len(records)


def partners(session, model, column: str) -> dict:  # noqa: ANN001
    out: dict = {}
    for row in session.scalars(select(model).order_by(model.id)):
        out.setdefault(row.bookmark_id, []).append(getattr(row, column))
    return out


def export(session, archive: zipfile.ZipFile, spaces: dict, rows: Kept, missing: list[str], media_names: dict[str, str]) -> dict:  # noqa: ANN001, PLR0913
    """Write them into `archive`; the manifest's counts. A file that is not there is named in `missing`."""
    names = _category_names(session)
    media = [{"id": r.id, **_row(r, _LEFT), "category": names.get(r.category_id), "space": spaces.get(r.workspace_id)}
             for r in rows.media]
    takes = [{"id": r.id, **_row(r, _LEFT), "note": r.entry_id, "source": r.source_id, "space": spaces.get(r.workspace_id)}
             for r in rows.recordings]
    notes, documents = partners(session, EntryBookmark, "entry_id"), partners(session, DocumentBookmark, "document_id")
    links = [{"id": r.id, **_row(r, _LEFT), "space": spaces.get(r.workspace_id), "notes": notes.get(r.id, []),
              "documents": documents.get(r.id, [])} for r in rows.bookmarks]
    archive.writestr(BOOKMARKS, json.dumps(links, ensure_ascii=False, indent=1))
    return {"pictures": _files_out(archive, MEDIA, media, missing, media_names),
            "recordings": _files_out(archive, RECORDINGS, takes, missing, {}), "bookmarks": len(links)}


def left_out(session, rows: Kept) -> dict:  # noqa: ANN001
    """What the folder does not hold, by its words, each with how many: for the manifest and the toast."""
    tables = database.Base.metadata.tables
    found = {left.words: session.scalar(select(func.count()).select_from(tables[left.table])) or 0 for left in LEFT_OUT}
    found["private pictures, recordings and links"] = rows.held_back
    return {words: count for words, count in found.items() if count}


# --- in --------------------------------------------------------------------------


def lazy(name: str) -> bool:
    """Whether a member stays in its zip until it is written: every file but the words and the records."""
    return not name.lower().endswith((".md", ".json"))


def place(rel: str, data: "bytes | zipread.Member", groups: dict) -> bool:
    """File one member that is ours; False when it is not."""
    if rel == BOOKMARKS or os.path.dirname(rel) + "/" in (MEDIA, RECORDINGS):
        groups["kept"][rel] = data
        return True
    return False


def _keeps(folder: str, name: str, record: dict) -> bool:
    """Whether the app keeps such a file there. The Library keeps any kind it has a record of (L-general-4610); one with
    none (a `Thumbs.db`) comes in only as a picture, a PDF or a video."""
    ending = os.path.splitext(name)[1].lower()
    return ending in _SOUND if folder == RECORDINGS else bool(record) or ending in picture_kinds.MEDIA


def _lands_as(record: dict, member: str) -> str | None:
    """The stored name a record asks for, when it is one the app makes and of the file's own kind."""
    asked = record.get("filename")
    fits = isinstance(asked, str) and _MINTED.fullmatch(asked) and os.path.splitext(asked)[1] == os.path.splitext(member)[1].lower()
    return asked if fits else None


def _stored(rel: str, name: str, files: dict, skipped: list[str]) -> list[dict]:
    """One member's record, and its twins'."""
    sidecar = files.get(f"{rel}.json")
    record = (_json(sidecar) if sidecar else None) or {}
    stored = _lands_as(record, name) or (name if STORED_NAME.fullmatch(name) else None)
    if stored is None or not _keeps(f"{os.path.dirname(rel)}/", name, record):
        skipped.append(f"{rel}: not a kind of file the Library keeps")
        return []
    also = record.get("also") if isinstance(record.get("also"), list) else []
    twins = [twin for twin in also if isinstance(twin, dict) and _lands_as(twin, name)]
    landing = [{**record, "filename": stored}, *twins]
    return [{**row, "member": name, "data": files[rel]} for row in landing]


def _own_record(rel: str, name: str, files: dict) -> bool:
    """Whether a `.json` is a file the Library keeps, with a record of its own beside it, not the record of another. With
    `x.txt` there, `x.txt.json.json` can be a file somebody named that: only a record that says it is this one's counts."""
    beside = files.get(f"{rel}.json")
    if beside is None or rel[: -len(".json")] not in files:
        return beside is not None
    record = _json(beside) or {}
    return record.get("filename") == name or _lands_as(record, name) is not None


def _records_in(folder: str, files: dict, skipped: list[str]) -> list[dict]:
    """One record per stored file: a sidecar cannot choose where a file lands. It lands under the member's own name,
    or under the app's kind of name its record says it had."""
    out = []
    for rel in sorted(rel for rel in files if rel.startswith(folder)):
        name = rel[len(folder):]
        if name.endswith(".json") and not _own_record(rel, name, files):
            if rel[: -len(".json")] not in files:
                skipped.append(f"{rel[:-len('.json')]}: missing from the folder")
            continue
        out.extend(_stored(rel, name, files, skipped))
    return out


def _links_in(data: bytes | None, skipped: list[str]) -> list[dict]:
    if data is None:
        return []
    try:
        rows = json.loads(data)
    except ValueError:
        rows = None
    if not isinstance(rows, list):
        skipped.append(f"{BOOKMARKS}: the bookmarks could not be read")
        return []
    return [row for row in rows if isinstance(row, dict) and isinstance(row.get("url"), str) and row["url"]]


def read(files: dict, skipped: list[str]) -> dict:
    """The records in the folder, for `ReadResult.extra`."""
    return {"media": _records_in(MEDIA, files, skipped), "recordings": _records_in(RECORDINGS, files, skipped),
            "bookmarks": _links_in(files.get(BOOKMARKS), skipped)}


class Landing:
    """One import's files coming in: which space each goes to, what is already here, and how many came."""

    def __init__(self, session, spaces: dict, said: list[str]) -> None:  # noqa: ANN001
        self.session, self.spaces, self.said = session, spaces, said
        self.files = 0
        #: Those of them no note has, by stored name: the report says they are in the Library.
        self.loose: set[str] = set()
        #: Old number to new, for what a map's card can stand for beside a note (`folder_refs.point`).
        self.new: dict[str, dict] = {"document": {}, "link": {}}

    def _taken(self, model) -> set[str]:  # noqa: ANN001
        """Every name in use, other spaces' and the locked vault's included: read from the table, not through a space."""
        table = model.__table__
        return set(self.session.execute(select(table.c.filename)).scalars())

    def _sealed(self, row, record: dict) -> bool | None:  # noqa: ANN001
        """Whether its bytes are sealed as they land; None when they should be and the vault is shut."""
        placed = place_in(self.session, row, record, self.spaces, self.said)
        if not placed or (record.get("in_private_note") and vault.key() is None):
            return None
        return bool(record.get("in_private_note")) or sealed_files.wanted(self.session, row.workspace_id)

    def take(self, model, folder: str, records: list[dict]):  # noqa: ANN001, ANN201
        """(new row, record) for each file not already here, its bytes on disk before its row is. A row
        whose file was lost gets it back."""
        taken = self._taken(model)
        for record in records:
            path = _where(folder) / record["filename"]
            if record["filename"] in taken:
                if not path.is_file() and self._put_back(model, path, record):
                    self._count(record)
                if model is Recording and (row := self._here(model, record)) is not None:  # a picture's bin holds no row
                    back_from_bin(self.session, "recording", row, record)
                continue
            row = model(filename=record["filename"])
            sealed = self._sealed(row, record)
            if sealed is None:
                self.said.append(f"{folder}{record['filename']}: private; unlock private notes and import again")
                continue
            _restore(row, record, _LEFT | {"filename", "space", "category", "note", "source"})
            file_drop.unless_committed(self.session, path)
            _land(path, record["data"], sealed)
            row.size_bytes = len(record["data"])
            self._count(record)
            taken.add(record["filename"])
            yield row, record

    def _here(self, model, record: dict):  # noqa: ANN001, ANN202
        with including_binned(self.session):
            return self.session.scalar(select(model).where(model.filename == record["filename"]))

    def _count(self, record: dict) -> None:
        self.files += 1
        if not (record.get("note") or record.get("in_private_note")):
            self.loose.add(record["filename"])

    def in_library(self, notes: list) -> int:
        """How many of the files that came no note has or shows."""
        shown = {name for note in notes for name in manager_text.MEDIA_NAME_RE.findall(note.body or "")} if self.loose else set()
        return len(self.loose - shown)

    def _put_back(self, model, path: Path, record: dict) -> bool:  # noqa: ANN001
        row = self._here(model, record)
        if row is None:
            return False  # another space's, or the locked vault's: not ours to touch
        _land(path, record["data"], bool(getattr(row, "in_private_note", False)) or sealed_files.wanted(self.session, row.workspace_id))
        return True


def _land(path: Path, data: "bytes | zipread.Member", sealed: bool) -> None:
    """Written beside its place and moved in whole: an import that dies leaves no half a picture, only a
    `sealed_files.TMP_GLOB` stray the next start clears."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, tmp = tempfile.mkstemp(dir=path.parent, prefix=".seal-", suffix=".tmp")
    os.close(handle)
    try:
        for step in zipread.steps(data):
            sealed_files.append(Path(tmp), step, sealed=sealed)
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def room_for(extra: dict, notes: list) -> None:
    """Refused before anything is made when the disk cannot hold the files (the app's own full-disk answer)."""
    need = sum(len(r["data"]) for kind in ("media", "recordings") for r in extra.get(kind) or [])
    need += sum(len(data) for note in notes for data in note.files.values())
    if need and need > shutil.disk_usage(deps.get_config().data_dir).free:
        raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))


def write_media(landing: Landing, records: list[dict]) -> None:
    """The pictures, before the notes: making a note private seals the pictures its words show."""
    from tessellate.entry import manager, private_files

    session = landing.session
    for at, (row, record) in enumerate(landing.take(MediaUpload, MEDIA, records), 1):
        row.original_name = row.original_name or record["filename"]
        if record.get("category"):
            row.category_id = manager.get_or_create_category(session, record["category"]).id
        session.add(row)
        if record.get("in_private_note"):
            private_files.landed(session, row, True)
        if at % 100 == 0:
            session.commit()
    session.commit()


def write_recordings(landing: Landing, records: list[dict], idmap: dict) -> None:
    session, made = landing.session, []
    for row, record in landing.take(Recording, RECORDINGS, records):
        row.mime = _SOUND[os.path.splitext(record["filename"])[1].lower()]
        row.entry_id = idmap.get(record.get("note"))
        session.add(row)
        made.append((row, record))
    session.flush()
    new = {record.get("id"): row.id for row, record in made}
    for row, record in made:
        row.source_id = new.get(record.get("source"))
        _keep_updated(row, record)


def write_bookmarks(landing: Landing, records: list[dict], idmap: dict, docmap: dict) -> None:
    from tessellate.repo import Invalid, bookmarks

    session = landing.session
    with including_binned(session):  # the export carries the bin, so a re-import finds it here
        here = live_first(session.scalars(select(Bookmark)), lambda b: (b.url, day_of(b.created_at)))
    for record in records:
        row = here.get((record["url"], day_of(_parsed("created_at", record.get("created_at")))))
        if row is None:
            try:
                row = Bookmark(url=bookmarks.normalise_url(record["url"]))
            except Invalid as exc:
                landing.said.append(f"{BOOKMARKS}: {exc}")
                continue
            _restore(row, record, _LEFT | {"url", "space", "notes", "documents"})
            if not place_in(session, row, record, landing.spaces, landing.said):
                continue
            session.add(row)
            session.flush()
        else:
            back_from_bin(session, "bookmark", row, record)
        landing.new["link"][record.get("id")] = row.id
        for model, column, ids, now in ((EntryBookmark, "entry_id", record.get("notes"), idmap),
                                        (DocumentBookmark, "document_id", record.get("documents"), docmap)):
            wanted = {now[i] for i in ids or [] if now.get(i) is not None}
            held = set(session.scalars(select(getattr(model, column)).where(model.bookmark_id == row.id)))
            session.add_all(model(bookmark_id=row.id, **{column: i}) for i in sorted(wanted - held))
