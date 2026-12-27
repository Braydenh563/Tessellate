"""A private note's files, sealed with the note (L-general-643).

A file attached to a private note used to be stored in clear twice: its bytes
in `uploads/` and its extracted text in `attachments.ocr_text` (and its caption
and vision reading), and both went into every backup. A private space already
sealed its files (L-world-class-52); this does the same by the note's own
privacy. `database._sealed_owner_private` makes every write to such a row go
in encrypted; `set_private` calls `seal`/`unseal` here for the rows and files
already there; `seal_legacy` seals what an older version left plain.

**Existing data** (persisted, so not simply replaced): sealing needs the vault
key, which no migration at launch has, so the sweep runs when a session is
granted the key (`vault.granted_hooks`), as that session, on a thread. It is
idempotent and cheap when there is nothing to do (one query and a header read
per file), so it looks at every grant, on its thread: a file a sync brought in
plain is sealed at the next unlock too, and one left sealed under a row that
is no longer private (a crash after the commit, before the write back) is
opened.
Backup copies made before it are left as they were.

**Pictures in a note's text** (L-general-784): a `/media` upload is shared by
filename between notes, so it is sealed while any private note embeds it
(`MediaUpload.in_private_note`, kept true by `embed_media`) and written back
plain by `release_media` once none does, read from every private note's text.
A release that cannot read them (the vault locked) leaves it sealed: a stale
flag costs a picture staying sealed, never a leak.

**Pictures on a board or map** (L-general-789): a private board's pictures are
not in its text. A whiteboard object's `data` names the upload, and the board's
background does in `entries.board_settings`; both count as an embedding, read by
`board_media` and `_privately_embedded`. `seal`/`unseal` cover a board made
private or ordinary, and `_board_writes` (before flush, before commit) a picture
added to, edited on or taken off a board that is private. The board library is
notebook-wide and has no privacy, so it never seals anything.

**One writer at a time** (L-general-792): `_settle` reads a row's privacy and
then writes its file, and the unlock sweep and a request both call it; they
share `_settling`, so a seal that lands after the sweep's read is applied after
its write, never undone by it. Lock order (L-general-796): the SQLite write lock, when a
request holds it, comes before `_settling`; nothing under `_settling` writes (it reads on
its own WAL connection, which never waits for the writer), so there is no inversion.
"""

from __future__ import annotations

import importlib
import logging
import re
import threading
from pathlib import Path
from types import SimpleNamespace

from sqlalchemy import event, inspect as sa_inspect, select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from tessellate.core import crypto, jobs, paths, question_seal, sealed_files, sync_state, vault
from tessellate.core.database import (
    Attachment, Contact, Entry, MediaUpload, Space, WhiteboardObject, impersonate_workspace, seal_row, unseal_row,
)
from tessellate.core.database_base import note_private
from tessellate.entry.manager_text import MEDIA_NAME_RE, readable_content

logger = logging.getLogger(__name__)

#: `session.info` key: (kind, id) of the rows whose files follow the commit.
_PENDING = "private_files_pending"
#: `session.info` key: pictures a board write may have freed, released before the commit.
_RELEASE = "private_files_release"
#: Pictures released this transaction: read again once the file is plain (L-general-791).
_REREAD = "private_files_reread"
#: Words were sealed that the write-ahead log and the search segments still hold in the clear.
_SCRUB = "private_files_scrub"
_running = threading.Lock()
#: Held by every writer of a file's seal (the request path's `_settle` and the sweep's):
#: a file is read against its row and written back as one step (L-general-792).
_settling = threading.RLock()
#: Rows of each kind `_stale_sealed` looks at per call, and where its next call starts.
_SLICE = 500
_cursor: dict[str, int] = {}


def _path(stored_name: str | None, kind: str = "attachment") -> Path | None:
    from tessellate.core import deps

    config = deps.get_config()
    folder = config.uploads_dir if kind == "attachment" else config.data_dir / "media"
    try:
        return paths.contained(folder, stored_name or "")
    except paths.OutsideFolder:
        return None


def _rows(session: Session, entry: Entry) -> list[Attachment]:
    with impersonate_workspace(session, ""):
        return list(session.scalars(select(Attachment).where(Attachment.entry_id == entry.id)))


def _queue(session: Session, row: Attachment | MediaUpload) -> None:
    """The file follows its row once the transaction lands (`_settle`), never
    before: a rollback must not leave a public note's file sealed, or a
    private note's plain (review of L-general-643)."""
    if row.id is not None:
        kind = "attachment" if isinstance(row, Attachment) else "media"
        session.info.setdefault(_PENDING, set()).add((kind, row.id))


def seal(session: Session, entry: Entry) -> int:
    """The note was made private: its files' text sealed now, their bytes after the commit. How many files."""
    if entry.is_board:
        _embed(session, board_media(session, [entry.id]))
    rows = _rows(session, entry)
    for row in rows:
        seal_row(row, every_column=True)
        _queue(session, row)
    return len(rows)


def unseal(session: Session, entry: Entry) -> int:
    """The note was made ordinary: its files written back plain, unless its
    space is private, which keeps them sealed (`sealed_files.wanted`); its
    pictures too, unless another private note embeds them."""
    release_media(session, media_names(entry.content) | (board_media(session, [entry.id]) if entry.is_board else set()))
    if sealed_files.wanted(session, entry.workspace_id):
        return 0
    rows = _rows(session, entry)
    for row in rows:
        unseal_row(row)
        _queue(session, row)
    return len(rows)


#: Whether a file should be sealed, read from what was committed: its note is
#: private or its space is (the rule `database._sealed_owner_private` keeps).
_WANTED = text(
    "SELECT a.stored_name, e.is_private OR COALESCE((SELECT s.is_private FROM spaces s "
    "WHERE s.id = COALESCE(a.workspace_id, 'default')), 0) "
    "FROM attachments a JOIN entries e ON e.id = a.entry_id WHERE a.id = :id"
)
#: The same for a picture: a private note embeds it or its space is private.
_WANTED_MEDIA = text(
    "SELECT m.filename, m.in_private_note OR COALESCE((SELECT s.is_private FROM spaces s "
    "WHERE s.id = COALESCE(m.workspace_id, 'default')), 0) FROM media_uploads m WHERE m.id = :id"
)


_SOURCE = re.compile(r"\A/(files|media)/(?:pdf-page/)?([^/?#]+)")


def is_private_source(session: Session, url: str | None) -> bool:
    """Whether the picture or file at `url` belongs to something private: its note is, or it is sealed on disk."""
    found = _SOURCE.match(url or "")
    if not found:
        return False
    kind, name = found.groups()
    with impersonate_workspace(session, ""):  # the row may be in another space than the one asking
        if kind == "files":
            row = session.get(Attachment, int(name)) if name.isdecimal() else None
            if row is None:
                return True  # nothing to prove it is not private
            entry = session.get(Entry, row.entry_id)
            if entry is None or entry.is_private:
                return True
            path = _path(row.stored_name)
        else:
            upload = session.scalar(select(MediaUpload).where(MediaUpload.filename == name))
            if upload is not None and upload.in_private_note:
                return True
            path = _path(name, "media")
    return path is not None and path.is_file() and sealed_files.is_sealed(path)


def is_sealed(session: Session, kind: str, row_id: int) -> bool:
    """Whether this file ("attachment" or "upload") is a private one: what is read from it is private too."""
    found = session.execute(_WANTED if kind == "attachment" else _WANTED_MEDIA, {"id": row_id}).first()
    return bool(found and found[1])


def media_names(content: str | None) -> set[str]:
    """The `/media` uploads a note's readable text embeds."""
    return set(MEDIA_NAME_RE.findall(content or ""))


def _uploads(session: Session, names: set[str]) -> list[MediaUpload]:
    with impersonate_workspace(session, ""):
        return list(session.scalars(select(MediaUpload).where(MediaUpload.filename.in_(names))))


def embed_media(session: Session, content: str | None) -> None:
    """A private note's readable text embeds these pictures: flagged (SEC-A2:
    a locked session tells them from orphans by it) and sealed with the note.
    The caller holds the key: it has just read or written the note's text."""
    _embed(session, media_names(content))


def lands_sealed(session: Session, private: bool) -> bool | None:
    """Whether an upload is sealed as it lands: its space is private, or it is for a note about to be saved
    private (L-general-3340: it was plain on disk until the note was). None with the vault shut: refuse it."""
    if private and vault.key() is None and vault.exists(session):
        return None
    return (private and vault.key() is not None) or sealed_files.wanted(session, None)


def landed(session: Session, row: MediaUpload, private: bool) -> None:
    """Its row is flagged and sealed with it, as `embed_media` leaves it once the note is in."""
    if private and vault.key() is not None:
        row.in_private_note = True
        seal_row(row, every_column=True)


def owe_scrub(session: Session) -> None:
    """Something is being sealed: marked in the same transaction (`backup_tidy.owe_scrub`), so the
    scrub after the commit is done at the next start if this process does not live to do it."""
    from tessellate.core import backup_tidy

    backup_tidy.owe_scrub(session.connection())


def scrub_after_commit(session: Session) -> None:
    """Words that were plain are being sealed: no copy of them stays in the file once this commits."""
    owe_scrub(session)
    session.info[_SCRUB] = True


def _embed(session: Session, names: set[str]) -> None:
    if not names:
        return
    for row in _uploads(session, names):
        if not row.in_private_note:
            scrub_after_commit(session)  # its words were plain until now: the log still holds them
        row.in_private_note = True
        seal_row(row, every_column=True)
        _queue(session, row)


def edited(session: Session, entry: Entry, content: str) -> None:
    """A private note's new text, plain or already stored (`editing.stored_form`):
    the pictures it embeds are sealed, the ones it no longer does may be plain."""
    plain = readable_content(SimpleNamespace(content=content))
    embed_media(session, plain)
    release_media(session, media_names(readable_content(entry)) - media_names(plain), skip=entry.id)


def _readable(key: bytes, value: str | None) -> str:
    return crypto.decrypt(key, value) if isinstance(value, str) and crypto.is_encrypted(value) else (value or "")


def board_media(session: Session, board_ids: list[int], *, flush: bool = True) -> set[str]:
    """The `/media` uploads these boards show: their objects' pictures and their
    background, read from the stored rows as this transaction left them."""
    names: set[str] = set()
    if not board_ids:
        return names
    if flush:
        session.flush()  # not inside a flush: the caller says so
    key = vault.key()
    conn = session.connection()
    marks = ", ".join(f":b{i}" for i in range(len(board_ids)))
    args = {f"b{i}": board_id for i, board_id in enumerate(board_ids)}
    for (settings,) in conn.execute(text(f"SELECT board_settings FROM entries WHERE id IN ({marks})"), args):
        # L-whiteboard-165: a private board's settings are sealed (L-whiteboard-164).
        if crypto.is_encrypted(settings) and key is None:
            continue
        names |= media_names(_readable(key, settings))  # type: ignore[arg-type]
    for (data,) in conn.execute(text(f"SELECT data FROM whiteboard_objects WHERE board_id IN ({marks})"), args):
        if crypto.is_encrypted(data) and key is None:
            continue
        names |= media_names(_readable(key, data))  # type: ignore[arg-type]
    return names


def _privately_embedded(session: Session, skip: int | None) -> set[str] | None:
    """Every picture some private note but `skip` embeds, the bin's included (a
    restore brings it back); None when a private note's text cannot be read now."""
    key = vault.key()
    if key is None:
        return None
    names: set[str] = set()
    found = session.connection().execute(
        text("SELECT content FROM entries WHERE is_private = 1 AND id IS NOT :skip"), {"skip": skip}
    )
    for (content,) in found:
        try:
            readable = crypto.decrypt(key, content) if crypto.is_encrypted(content) else content
        except crypto.DecryptionError:
            # One that does not open with this key: unknown, so nothing is released
            # now; the next unlock's sweep settles it.
            logger.debug("a private note did not open with this key; pictures kept sealed")
            return None
        names |= media_names(readable)
    # L-general-789: a private board's pictures and background.
    try:
        for (data,) in session.connection().execute(
            text("SELECT o.data FROM whiteboard_objects o JOIN entries e ON e.id = o.board_id WHERE e.is_private = 1")
        ):
            names |= media_names(_readable(key, data))
        # L-whiteboard-165: and its settings (the background), sealed since L-whiteboard-164.
        for (settings,) in session.connection().execute(
            text("SELECT board_settings FROM entries WHERE is_private = 1 AND is_board = 1")
        ):
            names |= media_names(_readable(key, settings))
    except crypto.DecryptionError:
        logger.debug("a private board's object did not open with this key; pictures kept sealed")
        return None
    return names


def release_media(session: Session, names: set[str], skip: int | None = None) -> None:
    """These pictures may have lost their last private note (made ordinary,
    edited out, purged): each no private note still embeds (`skip`, the note
    being edited, is known not to) is written back plain, unless its space is
    private."""
    if not names:
        return
    session.flush()  # the scan below reads the notes as this transaction left them
    still = _privately_embedded(session, skip)
    if still is None:
        return
    for row in _uploads(session, names - still):
        if not row.in_private_note:
            continue
        row.in_private_note = False
        if not sealed_files.wanted(session, row.workspace_id):
            unseal_row(row)
            _queue(session, row)
            if row.id is not None:
                session.info.setdefault(_REREAD, set()).add(row.id)


def _settle(bind, ids: set[int]) -> None:  # noqa: ANN001
    """Bring each file into line with the committed rows. A file the key
    cannot reach now (the vault locked) is left; the next grant's sweep seals
    what is still plain."""
    with _settling, bind.connect() as conn:
        for kind, row_id in sorted(ids):
            found = conn.execute(_WANTED if kind == "attachment" else _WANTED_MEDIA, {"id": row_id}).first()
            path = _path(found[0], kind) if found is not None else None
            if path is None:
                continue
            try:
                sealed_files.seal(path) if found[1] else sealed_files.unseal(path)
            except sealed_files.SealedError:
                logger.warning("a private note's file was left as it was: the key is not loaded")
            except OSError as exc:
                # The commit has landed: a full disk must not fail the request. A file
                # left plain is sealed by the next grant's sweep (_plain_rows).
                logger.warning("a private note's file was left as it was: %s", type(exc).__name__)


def read_after_commit(session: Session, rows: list) -> None:
    """The pictures among `rows`, just written back plain (a private space made
    ordinary), are read once the commit lands: no model read them while private
    (L-general-805)."""
    ids = {row.id for row in rows if isinstance(row, MediaUpload) and row.id is not None}
    if ids:
        session.info.setdefault(_REREAD, set()).update(ids)


def scrub_private_leftovers(session: Session) -> None:
    """After a note is made private and committed: no word of it left in the
    file (SEC-03, security audit 2026-10-05).

    `set_private` removes the note's search rows, but FTS5 keeps a deleted
    row's tokens in its segment blobs behind a delete marker, so a PIN or a
    place name from a private note stayed readable with `strings` in the
    database, every backup and the export zip. This merges both FTS tables
    (`optimize`); every connection has `secure_delete` on
    (`database_manager`), so the freed pages are zeroed. Then it truncates the WAL, whose old frames still hold the plaintext pages.
    The checkpoint is best effort: a reader holding a snapshot can stop it
    from finishing, and the next one takes it the rest of the way.
    Most SQLite versions still leave a row's old copy on a page it moved off: a job then rewrites the
    file (`backup_tidy.clear_copies`), so the person who pressed Private does not wait for it.
    """
    from tessellate.core import backup_tidy, jobs
    from tessellate.core.backup import optimize_fts

    try:
        optimize_fts(session.connection())
        backup_tidy.scrub_paid(session.connection())
        session.commit()
    except OperationalError:
        # A full disk, or another writer: the note is private and saved, so this is not the
        # request's failure. The mark `owe_scrub` left has the next start do it.
        session.rollback()
        logger.warning("could not clear a private note's old words now; the next start does", exc_info=True)
        return
    raw = session.get_bind().raw_connection()
    try:
        raw.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    except Exception:  # noqa: BLE001  # best effort, see the docstring
        logging.getLogger("tessellate.entries").warning("could not checkpoint after making a note private", exc_info=True)
    finally:
        raw.close()
    if backup_tidy.copies_owed(session.get_bind()):
        jobs.enqueue("clear-copies", backup_tidy.clear_copies, session.get_bind(), dedupe_key="clear-copies")


@event.listens_for(Session, "after_commit")
def _settle_after_commit(session: Session) -> None:
    ids = session.info.pop(_PENDING, None)
    if ids:
        _settle(session.get_bind(), ids)
    reread = session.info.pop(_REREAD, None)
    if reread:
        _read_again(reread)
    if session.info.pop(_SCRUB, False):
        with Session(session.get_bind()) as scrubbing:
            scrub_private_leftovers(scrubbing)


#: Each reader `_read_again` clears, and its job's `dedupe_key` head (`captioning`, `vision_ocr`).
_READER_JOBS = {"caption": "caption", "vision": "read", "pdf": "read"}


def _read_again(ids: set[int]) -> None:
    """A picture flagged private while its caption or vision read ran was dropped
    (no key could seal the write); released, it is read again (L-general-791, owner
    2026-12-20). A reader that has its text already is skipped by `_due`; the file
    still sealed (no key to open it) takes the sealed path, which starts no model."""
    from tessellate.core import deps, media_process

    media = deps.get_config().data_dir / "media"
    try:
        with deps.get_db().session() as fresh:
            for upload in _uploads_by_id(fresh, ids):
                for reader, job_key in _READER_JOBS.items():
                    # A read still queued or running keeps its mark: clearing it would queue a second.
                    if not jobs.in_flight((job_key, upload.id)):
                        media_process._ASKED.discard((upload.id, reader))
                media_process.process_committed_upload(upload, media)
    except Exception:  # noqa: BLE001 - the commit has landed: a reader that cannot start is not a failed request
        logger.warning("a released picture was not queued to be read again", exc_info=True)


def _uploads_by_id(session: Session, ids: set[int]) -> list[MediaUpload]:
    with impersonate_workspace(session, ""):
        return list(session.scalars(select(MediaUpload).where(MediaUpload.id.in_(ids))))


@event.listens_for(Session, "after_soft_rollback")
def _forget_after_rollback(session: Session, previous_transaction) -> None:  # noqa: ANN001
    if not previous_transaction.nested:
        session.info.pop(_PENDING, None)
        session.info.pop(_RELEASE, None)
        session.info.pop(_REREAD, None)  # a release rolled back is no release: nothing is read again


def queue_release(session: Session, names: set[str]) -> None:
    """These pictures may have lost a private board: looked at before the commit."""
    if names:
        session.info.setdefault(_RELEASE, set()).update(names)


def _object_write(session: Session, obj: WhiteboardObject, private_boards: dict[int, bool]) -> None:
    gone = obj in session.deleted
    old = (obj.data,) if gone else (sa_inspect(obj).attrs.data.history.deleted if obj in session.dirty else ())
    queue_release(session, set().union(*(media_names(str(v)) for v in old)))
    board = obj.board_id
    if gone or board is None:
        return
    if board not in private_boards:  # one look per board in a flush, not one per object
        private_boards[board] = note_private(session, board)
    if private_boards[board]:
        _embed(session, media_names(str(obj.data)))


def _settings_write(session: Session, board: Entry) -> None:
    """Its background changed, or the board itself turned private or ordinary
    (a sync pull writes both): what it shows is embedded or freed."""
    state = sa_inspect(board).attrs
    if state.board_settings.history.has_changes():
        queue_release(session, set().union(*(media_names(v) for v in state.board_settings.history.deleted if isinstance(v, str))))
        if board.is_private:
            _embed(session, media_names(board.board_settings))
    if state.is_private.history.has_changes() and board.id is not None:
        shown = media_names(board.board_settings) | board_media(session, [board.id], flush=False)
        if board.is_private:
            _embed(session, shown)
        else:
            queue_release(session, shown)


@event.listens_for(Session, "before_flush")
def _board_writes(session: Session, flush_context, instances) -> None:  # noqa: ANN001
    """A picture put on, changed on or taken off a board (L-general-789): on a
    private board it is sealed as it lands; the one it no longer shows may be
    plain, which `_release_board_pictures` decides before the commit."""
    private_boards: dict[int, bool] = {}
    for obj in (*session.new, *session.dirty, *session.deleted):
        if isinstance(obj, WhiteboardObject):
            _object_write(session, obj, private_boards)
        elif isinstance(obj, Entry) and obj.is_board and obj in session.dirty:
            _settings_write(session, obj)


@event.listens_for(Session, "before_commit")
def _release_board_pictures(session: Session) -> None:
    if session.new or session.dirty or session.deleted:
        session.flush()  # the commit's own flush comes after this event: `_board_writes` runs in it
    names = session.info.pop(_RELEASE, None)
    if names:
        release_media(session, names)


def _plain_rows(session: Session) -> list[int]:
    """Private notes' files with plain bytes or plain text, read from the
    table itself (the column type would hand back the decrypted text)."""
    found = session.connection().execute(
        text(
            "SELECT a.id, a.stored_name, a.filename, a.ocr_text, a.caption, a.vision_ocr_text "
            "FROM attachments a JOIN entries e ON e.id = a.entry_id WHERE e.is_private = 1"
        )
    )
    ids = []
    for attachment_id, stored_name, *values in found:
        plain_text = any(isinstance(v, str) and v and not crypto.is_encrypted(v) for v in values)
        path = _path(stored_name)
        if plain_text or (path is not None and sealed_files.plain_file(path)):
            ids.append(attachment_id)
    return ids


def _plain_media(session: Session) -> list[int]:
    """Pictures a private note embeds with plain bytes or plain text."""
    found = session.connection().execute(
        text(
            "SELECT id, filename, original_name, ocr_text, caption, vision_ocr_text "
            "FROM media_uploads WHERE in_private_note = 1"
        )
    )
    ids = []
    for upload_id, filename, *values in found:
        plain_text = any(isinstance(v, str) and v and not crypto.is_encrypted(v) for v in values)
        path = _path(filename, "media")
        if plain_text or (path is not None and sealed_files.plain_file(path)):
            ids.append(upload_id)
    return ids


def readable(session: Session) -> tuple[list[int], list[int]]:
    """The private files and pictures anyone could read as they are stored, for "Check my private notes"."""
    return _plain_rows(session), _plain_media(session)


def _stale_sealed(session: Session) -> set[tuple[str, int]]:
    """Files still sealed that nothing wants sealed: the process died between
    the commit that cleared a row's privacy and the file's write back
    (`_settle`), which would leave it sealed under a plain row for good. Only
    a file whose row is public and whose space is not private is read, from
    the committed rows."""
    conn = session.connection()
    stale: set[tuple[str, int]] = set()
    for kind, query in (
        ("attachment", "SELECT a.id, a.stored_name FROM attachments a JOIN entries e ON e.id = a.entry_id WHERE e.is_private = 0 AND a.id > :after ORDER BY a.id LIMIT :n"),
        ("media", "SELECT id, filename FROM media_uploads WHERE in_private_note = 0 AND id > :after ORDER BY id LIMIT :n"),
    ):
        # The cursor is per database: two notebooks in one process do not skip each other's rows.
        at = (str(conn.engine.url), kind)
        rows = conn.execute(text(query), {"after": _cursor.get(at, 0), "n": _SLICE}).fetchall()
        # L-general-794: a slice per unlock (a whole 4000-file notebook cost ~110 ms of CPU
        # each time); the cursor wraps, so every file is looked at within a few unlocks.
        _cursor[at] = rows[-1][0] if len(rows) == _SLICE else 0
        found_here: list[int] = []
        for row_id, name in rows:
            path = _path(name, kind)
            if path is not None and sealed_files.is_sealed(path):
                found = conn.execute(_WANTED if kind == "attachment" else _WANTED_MEDIA, {"id": row_id}).first()
                if found is not None and not found[1]:
                    stale.add((kind, row_id))
                    found_here.append(row_id)
        if found_here:
            # Settled only after the commit: if that fails, the next unlock starts at the
            # first stale file again instead of waiting for the cursor to wrap.
            _cursor[at] = min(found_here) - 1
    return stale


def shown_privately(session: Session) -> set[str]:
    """Every picture a private note or board shows, as far as it can be read now: with the vault locked, none."""
    return _privately_embedded(session, None) or set()


def flag_embedded(session: Session) -> int:
    """A picture a private note or board shows that was never flagged (an older version's, or the note came by a sync):
    flagged and sealed, as `embed_media` leaves it (L-general-789, L-general-4797). How many. The caller holds the key."""
    names = _privately_embedded(session, None)
    if names is None:  # one note does not open: the boards at least
        boards = list(session.connection().execute(text("SELECT id FROM entries WHERE is_private = 1 AND is_board = 1")).scalars())
        names = board_media(session, boards)
    flagged = 0
    for row in _uploads(session, names):
        if not row.in_private_note:
            row.in_private_note = True
            seal_row(row, every_column=True)
            _queue(session, row)
            flagged += 1
    return flagged


def _release_unreferenced(session: Session) -> int:
    """Pictures still flagged though nothing private shows them: a release that
    could not read the notes (the vault locked) left them, and this has the key.
    How many were written back."""
    from tessellate.entry import stay_home

    flagged = set(session.connection().execute(text("SELECT filename FROM media_uploads WHERE in_private_note = 1")).scalars())
    still = _privately_embedded(session, None) if flagged else None
    if still is None:
        return 0
    before = {row.id for row in _uploads(session, flagged - still)}
    stay_home.keep_pictures(session, flagged - still)  # its note was deleted for good while nobody could read it
    release_media(session, flagged - still)
    return len(before)


def mark_sealed_contacts(session: Session) -> int:
    """Contacts an older version left sealed on disk and marked ordinary, once their private space was gone: private
    from here on, or their next edit is written in the clear (L-general-3460). How many."""
    private = select(Space.id).where(Space.is_private.is_(True))
    found = session.execute(text("SELECT id FROM contacts WHERE is_private = 0 AND (name LIKE :sealed OR description LIKE :sealed"
                                 " OR details LIKE :sealed OR fields LIKE :sealed OR birthday LIKE :sealed)"),
                            {"sealed": crypto.PREFIX + "%"}).scalars().all()
    rows = session.scalars(select(Contact).where(Contact.id.in_(found), Contact.workspace_id.not_in(private))).all()
    for row in rows:
        row.is_private = True
    session.commit()
    return len(rows)


def seal_legacy() -> int:
    """Seal every private note's file an older version left plain. Needs the
    key (`vault.key()`); returns how many files it changed. Each note's
    privacy is read again just before its row is sealed (a note made ordinary
    since the list was taken is left), and the files are rewritten after the
    commit, outside the write transaction."""
    from tessellate.core import deps

    if vault.key() is None:
        return 0
    with deps.get_db().session() as session:
        ids, media_ids, read = _plain_rows(session), _plain_media(session), _privately_embedded(session, None) is not None
        stale = _stale_sealed(session)
        session.rollback()  # end the read, so the checks below see later commits
        sealed = 0
        with impersonate_workspace(session, ""):
            sealed += flag_embedded(session) + _release_unreferenced(session) + mark_sealed_contacts(session)
            sealed += importlib.import_module("tessellate.entry.private_sets").seal_legacy(session)
            sealed += importlib.import_module("tessellate.entry.private_answers").sweep(session)
            for attachment_id in ids:
                row = session.get(Attachment, attachment_id)
                if row is None or not note_private(session, row.entry_id):
                    continue
                seal_row(row, every_column=True)
                _queue(session, row)
                sealed += 1
            for upload_id in media_ids:
                upload = session.get(MediaUpload, upload_id)
                if upload is None or not upload.in_private_note:
                    continue
                seal_row(upload, every_column=True)
                _queue(session, upload)
                sealed += 1
        session.commit()
        if stale:
            _settle(session.get_bind(), stale)  # written back plain, as `_settle` does for a committed row
            sealed += len(stale)
    if read:
        sync_state.pictures_checked(deps.get_config().data_dir, True)
    return sealed


def _sweep(token: str) -> None:
    if not _running.acquire(blocking=False):
        return  # one sweep at a time; the next grant looks again
    try:
        with vault.acting_for(token):
            try:
                seal_legacy()
            except Exception:  # noqa: BLE001  # the vault locked part way, a file in use: the next grant tries again
                logger.warning("sealing a private note's older files stopped part way", exc_info=True)
            #: The same grant seals the questions an older version left plain (L-general-804).
            from tessellate.core import deps

            question_seal.seal_legacy(deps.get_db())
    except Exception:  # noqa: BLE001  # the vault locked part way: the next grant carries on
        logger.warning("sealing older questions stopped part way", exc_info=True)
    finally:
        _running.release()


def after_grant(token: str) -> None:
    """A session was granted the key: if any private note's file is still
    plain, seal it on a thread as that session, so the unlock is not held."""
    from tessellate.core import deps

    if deps._db is None:  # a key granted with no notebook open (a script): nothing to sweep
        return
    jobs.thread("seal-private-files", lambda: _sweep(token))


vault.granted_hooks.append(after_grant)
