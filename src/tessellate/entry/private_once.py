"""One pass, once per notebook, over rows written before private notes and contacts were sealed whole.

A reminder on a private note is sealed as making the note private now seals it. A person a sealed contact made is
taken back out of the plain entity table (`repo/other_names.seal`); no record of the making was kept then, so it is
proved from what only that path writes: the model mark "local", the contact's own name and a creation in the same
moment. It runs when a session is first granted the key, as that session."""

from __future__ import annotations

import logging
from datetime import timedelta

from sqlalchemy import Text, delete, select, type_coerce, update

from tessellate.core import vault

_log = logging.getLogger(__name__)
#: Its own name: a notebook the earlier, narrower pass marked ("private_copies") still gets this one.
MARK = ("backfilled", "private_sealed_4")
_SAME_MOMENT = timedelta(seconds=1)


def run(session) -> None:  # noqa: ANN001
    """Needs the key; runs once."""
    import importlib

    from tessellate.core import database
    from tessellate.entry.manager import log_action

    if vault.key() is None:
        return
    names = importlib.import_module("tessellate.repo.other_names")
    with database.impersonate_workspace(session, ""):
        log = database.AuditLog
        if session.scalar(select(log.id).where(log.action == MARK[0], log.entity_type == MARK[1]).limit(1)):
            return
        importlib.import_module("tessellate.entry.private_files").owe_scrub(session)
        noted = select(database.Reminder.entry_id).where(database.Reminder.entry_id.is_not(None))
        private = select(database.Entry).where(database.Entry.is_private.is_(True), database.Entry.id.in_(noted))
        reindex = importlib.import_module("tessellate.entry.manager_private")._reindex_reminders
        for entry in session.scalars(private).all():
            reindex(session, entry.id, True)
        _seal_left_readable(session)
        #: An older run title names its recording, overview or document, and cannot say whether that one is private.
        runs = database.JobRunLog
        plain = {runs.title: "A finished run", runs.label: "A finished run", runs.lines: []}
        session.execute(update(runs).where(runs.kind.in_(("transcription", "studio", "code-run"))).values(plain))
        for contact in session.scalars(select(database.Contact).where(database.Contact.entity_id.is_not(None))).all():
            if not (contact.is_private or contact.workspace_id in database._private_space_ids(session)):  # noqa: SLF001
                continue
            entity = session.get(database.Entity, contact.entity_id)
            if entity is None or entity.model != "local" or entity.name != contact.name:
                continue
            if abs(entity.created_at.replace(tzinfo=None) - contact.created_at.replace(tzinfo=None)) > _SAME_MOMENT:
                continue
            contact.made_entity_id = entity.id
            names.seal(session, contact)
        #: Names left by notes made private or deleted for good while only the mention went.
        importlib.import_module("tessellate.entry.names_let_go").let_go(session)
        log_action(session, MARK[0], MARK[1], 0)
    importlib.import_module("tessellate.entry.manager_private").scrub_private_leftovers(session)  # commits


def _seal_left_readable(session) -> None:  # noqa: ANN001
    """Columns that are sealed now and were not before: every row whose owner is private."""
    from tessellate.core import database
    from tessellate.entry.bin import including_binned

    models = (database.Entry, database.Document, database.Bookmark, database.MediaUpload, database.Attachment, database.PageRead, database.BinnedReading, database.Recording, database.DocumentRevision, database.Category, database.NoteGroup, database.AskTurn)
    with including_binned(session):
        for model in models:
            for row in session.scalars(select(model)):
                if database._sealed_owner_private(session, row):  # noqa: SLF001
                    database.seal_row(row, every_column=True)
        _empties_back(session, models)
        private = select(database.Entry.id).where(database.Entry.is_private.is_(True))
        session.execute(delete(database.EntryProperty).where(database.EntryProperty.entry_id.in_(private)))


def _empties_back(session, models) -> None:  # noqa: ANN001
    """An empty value an earlier write sealed reads as present (`has_icon`, `has_text` count what is stored)."""
    from tessellate.core import crypto, database

    connection = session.connection()
    for model in models:
        table = model.__table__
        for name in database._SEALED_COLUMNS.get(model, ()):  # noqa: SLF001
            column = table.c[name]
            raw = select(table.c.id, type_coerce(column, Text)).where(column.startswith(crypto.PREFIX, autoescape=True))
            for row_id, value in connection.execute(raw).all():
                try:
                    opened = crypto.decrypt(vault.key(), value)
                except crypto.DecryptionError:
                    continue
                if opened in ("", "[]"):
                    connection.execute(table.update().where(table.c.id == row_id).values({name: type_coerce(opened, Text)}))


def _sweep(token: str) -> None:
    from tessellate.core import deps

    try:
        with vault.acting_for(token), deps.get_db().session() as session:
            run(session)
    except Exception:  # noqa: BLE001  # the vault locked part way: the next grant tries again
        _log.warning("sealing older private copies stopped part way", exc_info=True)


def after_grant(token: str) -> None:
    from tessellate.core import deps, jobs

    if deps._db is None:  # a key granted with no notebook open (a script)
        return
    jobs.thread("seal-private-copies", lambda: _sweep(token))


vault.granted_hooks.append(after_grant)
