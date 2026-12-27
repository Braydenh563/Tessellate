"""A private note's tags, sealed with the note (L-general-779).

`entries.tags` (and the suggested and discarded lists) and
`entry_revisions.tags` are `SealedText` columns: `database._seal_private_writes`
seals every write to a private note's row, so a tag added to one lands
encrypted, and the search index (triggers on `entries`), the vocabulary table
and every backup copy hold only ciphertext. The audit log's before/after
payloads seal their `tags` list the way they seal `content`
(`events._sealed_tag_states`, read back by `events.tags_in`). While the vault is
locked a sealed column reads as "[]", so the tag list, the note and its history
show none (`manager.shown_tags` and the tag counts already hid them).

`seal` and `unseal` cover a note made private or ordinary, `seal_legacy` what an
older version left plain: sealing needs the key, which no migration at launch
has, so it runs when a session is granted the key (`vault.granted_hooks`), on a
thread as that session, as the private board settings do. It is idempotent and
one query when there is nothing to do. Backup copies made before it are left as
they were.
"""

from __future__ import annotations

import json
import logging
from contextlib import contextmanager


from sqlalchemy import select, text
from sqlalchemy.orm import Session

from tessellate.entry import private_files, provenance
from tessellate.ai import adapt_capture
from tessellate.core import crypto, jobs, vault
from tessellate.core.database_base import PackedText
from tessellate.core.database import Entry, EntryRevision, seal_row, unseal_row
from tessellate.core.database_models_more import AuditLog
from tessellate.entry.manager import tags_from_json

_log = logging.getLogger(__name__)

#: `session.info`: the tags a bulk seal has collected.
_PENDING = "tags_to_forget"
_PAYLOAD_SIDES = ("before", "after")


def _sealed_payload(payload: dict, key: bytes) -> dict | None:
    """`payload` with each side's plain `tags` list and text sealed, or None when none is plain."""
    fresh = {}
    for side in _PAYLOAD_SIDES:
        state = payload.get(side)
        if not isinstance(state, dict):
            continue
        if isinstance(state.get("tags"), list):
            state = fresh[side] = {**state, "tags": crypto.encrypt(key, json.dumps(state["tags"]))}
        words = state.get("content")
        if isinstance(words, str) and words and not crypto.is_encrypted(words):
            fresh[side] = {**state, "content": crypto.encrypt(key, words)}
    return {**payload, **fresh} if fresh else None


def ordinary(session: Session, wanted: set[str]) -> set[str]:
    """Which of `wanted` (lower case) a note that is neither private nor deleted carries."""
    held: set[str] = set()
    if not wanted:
        return held
    query = select(Entry.tags).where(Entry.is_private == False, Entry.is_deleted == False)  # noqa: E712
    for raw in session.scalars(query):
        held |= wanted & {tag.lower() for tag in tags_from_json(raw)}
        if held == wanted:
            break
    return held


def forget_unshared(session: Session, tags: list[str]) -> None:
    """A tag only private notes carry leaves the capture defaults' file (`adapt/capture.json`)."""
    from tessellate.core import deps

    wanted = {tag.lower() for tag in tags}
    if not wanted:
        return
    try:
        adapt_capture.forget_tags(deps.get_config().data_dir, wanted - ordinary(session, wanted))
    except Exception:  # noqa: BLE001 - a learned default never stops a note being sealed
        _log.warning("The learned tags could not be cleared", exc_info=True)


def seal(session: Session, entry: Entry, key: bytes) -> None:
    """A note just made private: its tag columns, its revisions' and its audit payloads."""
    revisions = session.scalars(select(EntryRevision).where(EntryRevision.entry_id == entry.id)).all()
    tags = [tag for row in (entry, *revisions) for tag in tags_from_json(row.tags)]
    seal_row(entry, every_column=True)
    for revision in revisions:
        seal_row(revision, every_column=True)
    for row in session.scalars(select(AuditLog).where(AuditLog.entity_type == "entry", AuditLog.entity_id == entry.id)):
        sealed = _sealed_payload(row.payload, key) if isinstance(row.payload, dict) else None
        if sealed is not None:
            row.payload = sealed  # a new dict: the JSON column only notices a new value
    pending = session.info.get(_PENDING)
    if pending is None:
        forget_unshared(session, tags)
    else:
        pending.extend(tags)


@contextmanager
def forgetting_once(session: Session):  # noqa: ANN201
    """Around a bulk seal: `forget_unshared` reads every ordinary note's tags,
    so it runs once for all of them rather than once a note."""
    if session.info.get(_PENDING) is not None:
        yield  # already inside one
        return
    session.info[_PENDING] = []
    try:
        yield
        forget_unshared(session, session.info[_PENDING])
    finally:
        del session.info[_PENDING]


def unseal(session: Session, entry: Entry) -> None:
    """A note made ordinary again: the columns are written back as plain text
    (the history sheet reads a sealed payload either way)."""
    unseal_row(entry)
    for revision in session.scalars(select(EntryRevision).where(EntryRevision.entry_id == entry.id)):
        unseal_row(revision)


def _seal_paths(session: Session, key: bytes) -> int:
    """Private notes sealed by an earlier version still name their file in plain text."""
    rows = session.scalars(
        select(Entry).where(
            Entry.is_private.is_(True), Entry.source_path != "", Entry.source_path.not_like("%#sealed-%")
        )
    ).all()
    changed = 0
    for entry in rows:
        sealed = provenance.sealed_path(entry.source_path, key)
        changed += sealed != entry.source_path
        entry.source_path = sealed
    return changed


def seal_legacy(session: Session | None = None) -> int:
    """Seal every private note's tags, file name and past words an older version left plain. Needs the key;
    returns how many values it sealed. Raw SQL, as the typed column reads plaintext."""
    from tessellate.core import deps

    key = vault.key()
    if key is None:
        return 0
    own = session is None
    session = session or deps.get_db().session()
    try:
        sealed = _seal_columns(session, key) + _seal_payloads(session, key) + _seal_paths(session, key)
        if sealed:
            private_files.scrub_after_commit(session)
            session.commit()
        return sealed
    finally:
        if own:
            session.close()


def _seal_columns(session: Session, key: bytes) -> int:
    sealed = 0
    packed = PackedText()
    queries = (
        ("entries", ("tags", "suggested_tags", "discarded_tags"), "is_private = 1"),
        ("entry_revisions", ("tags", "content"), "entry_id IN (SELECT id FROM entries WHERE is_private = 1)"),
        ("reminders", ("text", "description", "location", "people"), "entry_id IN (SELECT id FROM entries WHERE is_private = 1)"),
    )
    conn = session.connection()
    for table, columns, where in queries:
        for column in columns:
            rows = conn.execute(
                text(f"SELECT id, {column} FROM {table} WHERE {where} AND {column} IS NOT NULL AND {column} != '' AND {column} NOT LIKE :p"),  # noqa: S608 (names are literals above)
                {"p": crypto.PREFIX + "%"},
            ).all()
            for row_id, held in rows:
                # A past version is kept packed (`PackedText`): bytes, sealed or plain, which LIKE cannot tell apart.
                value = packed.process_result_value(held, None)
                if value.startswith(crypto.PREFIX):
                    continue
                conn.execute(text(f"UPDATE {table} SET {column} = :v WHERE id = :i"), {"v": crypto.encrypt(key, value), "i": row_id})  # noqa: S608
                sealed += 1
    return sealed


def _seal_payloads(session: Session, key: bytes) -> int:
    private = set(session.scalars(select(Entry.id).where(Entry.is_private.is_(True))))
    if not private:
        return 0
    sealed = 0
    for row in session.scalars(select(AuditLog).where(AuditLog.entity_type == "entry", AuditLog.entity_id.in_(private))):
        fresh = _sealed_payload(row.payload, key) if isinstance(row.payload, dict) else None
        if fresh is not None:
            row.payload = fresh
            sealed += 1
    return sealed


def _sweep(token: str) -> None:
    try:
        with vault.acting_for(token):
            seal_legacy()
    except Exception:  # noqa: BLE001  # the vault locked part way: the next grant tries again
        _log.warning("sealing private note tags stopped part way", exc_info=True)


def after_grant(token: str) -> None:
    """A session was granted the key: seal any tags an older version left plain, on a thread as that session."""
    from tessellate.core import deps

    if deps._db is None:  # a key granted with no notebook open (a script)
        return
    jobs.thread("seal-private-tags", lambda: _sweep(token))


vault.granted_hooks.append(after_grant)
