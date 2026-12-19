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
per private note's file), so it looks at every grant: a file a sync brought in
plain is sealed at the next unlock too.
Backup copies made before it are left as they were.
"""

from __future__ import annotations

import logging
import threading
from pathlib import Path

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from tessellate.core import crypto, jobs, paths, sealed_files, vault
from tessellate.core.database import Attachment, Entry, impersonate_workspace, seal_row, unseal_row

logger = logging.getLogger(__name__)

_COLUMNS = ("ocr_text", "caption", "vision_ocr_text")
_running = threading.Lock()


def _path(stored_name: str | None) -> Path | None:
    from tessellate.core import deps

    try:
        return paths.contained(deps.get_config().uploads_dir, stored_name or "")
    except paths.OutsideFolder:
        return None


def _rows(session: Session, entry: Entry) -> list[Attachment]:
    with impersonate_workspace(session, ""):
        return list(session.scalars(select(Attachment).where(Attachment.entry_id == entry.id)))


def seal(session: Session, entry: Entry) -> int:
    """The note was made private: its files' text and bytes sealed. How many files."""
    rows = _rows(session, entry)
    for row in rows:
        seal_row(row, every_column=True)
        path = _path(row.stored_name)
        if path is not None:
            sealed_files.seal(path)
    return len(rows)


def unseal(session: Session, entry: Entry) -> int:
    """The note was made ordinary: its files written back plain, unless its
    space is private, which keeps them sealed (`sealed_files.wanted`)."""
    if sealed_files.wanted(session, entry.workspace_id):
        return 0
    rows = _rows(session, entry)
    for row in rows:
        unseal_row(row)
        path = _path(row.stored_name)
        if path is not None:
            sealed_files.unseal(path)
    return len(rows)


def _plain_rows(session: Session) -> list[int]:
    """Private notes' files with plain bytes or plain text, read from the
    table itself (the column type would hand back the decrypted text)."""
    found = session.connection().execute(
        text(
            "SELECT a.id, a.stored_name, a.ocr_text, a.caption, a.vision_ocr_text "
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


def seal_legacy() -> int:
    """Seal every private note's file an older version left plain. Needs the
    key (`vault.key()`); returns how many files it changed."""
    from tessellate.core import deps

    if vault.key() is None:
        return 0
    with deps.get_db().session() as session:
        ids = _plain_rows(session)
        with impersonate_workspace(session, ""):
            for attachment_id in ids:
                row = session.get(Attachment, attachment_id)
                if row is None:
                    continue
                seal_row(row, every_column=True)
                path = _path(row.stored_name)
                if path is not None:
                    sealed_files.seal(path)
        session.commit()
    return len(ids)


def _sweep(token: str) -> None:
    if not _running.acquire(blocking=False):
        return  # one sweep at a time; the next grant looks again
    try:
        with vault.acting_for(token):
            seal_legacy()
    except Exception:  # noqa: BLE001  # the vault locked part way, a file in use: the next grant tries again
        logger.warning("sealing a private note's older files stopped part way", exc_info=True)
    finally:
        _running.release()


def after_grant(token: str) -> None:
    """A session was granted the key: if any private note's file is still
    plain, seal it on a thread as that session, so the unlock is not held."""
    from tessellate.core import deps

    if deps._db is None:  # a key granted with no notebook open (a script): nothing to sweep
        return
    with deps.get_db().session() as session:
        if not _plain_rows(session):
            return
    jobs.thread("seal-private-files", lambda: _sweep(token))


vault.granted_hooks.append(after_grant)
