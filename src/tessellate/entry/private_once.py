"""One pass, once per notebook, over rows written before private copies were guarded: it changes only what is
provably the app's own.

Reminders on a private note that are its "Follow up:" line or an exact copy of it are replaced, the original kept
sealed (`repo/reminders_private`). A person a sealed contact made is taken back out of the plain entity table; no
record of that was kept then, so it is proved from what only that path writes: the model mark "local", the contact's
own name and a creation in the same moment. It runs when a session is first granted the key, as that session."""

from __future__ import annotations

import logging
from datetime import timedelta

from sqlalchemy import select

from tessellate.core import vault

_log = logging.getLogger(__name__)
_MARK = ("backfilled", "private_copies")
_SAME_MOMENT = timedelta(seconds=1)


def run(session) -> None:  # noqa: ANN001
    """Needs the key. The pass over old rows runs once; waiting reminders are given back each time."""
    import importlib

    from tessellate.core import database
    from tessellate.entry import private_space
    from tessellate.entry.manager import log_action
    from tessellate.entry.manager_text import readable_content

    if vault.key() is None:
        return
    reminders = importlib.import_module("tessellate.repo.reminders_private")
    contacts = importlib.import_module("tessellate.repo.contacts")
    with database.impersonate_workspace(session, ""):
        reminders.restore_orphans(session)  # every unlock: a purge while locked leaves some waiting
        session.commit()
        log = database.AuditLog
        if session.scalar(select(log.id).where(log.action == _MARK[0], log.entity_type == _MARK[1]).limit(1)):
            return
        session.connection().exec_driver_sql("PRAGMA secure_delete=ON")
        noted = select(database.Reminder.entry_id).where(database.Reminder.entry_id.is_not(None))
        private = select(database.Entry).where(database.Entry.is_private.is_(True), database.Entry.id.in_(noted))
        reindex = importlib.import_module("tessellate.entry.manager_private")._reindex_reminders
        for entry in session.scalars(private).all():
            reminders.seal_for(session, entry, readable_content(entry))
            reindex(session, entry.id, True)
        for contact in session.scalars(select(database.Contact).where(database.Contact.entity_id.is_not(None))).all():
            if not (contact.is_private or private_space.is_private_space(session, contact.workspace_id)):
                continue
            entity = session.get(database.Entity, contact.entity_id)
            if entity is None or entity.model != "local" or entity.name != contact.name:
                continue
            if abs(entity.created_at.replace(tzinfo=None) - contact.created_at.replace(tzinfo=None)) > _SAME_MOMENT:
                continue
            contact.made_entity_id = entity.id
            contacts.drop_own_entity(session, contact)
        log_action(session, _MARK[0], _MARK[1], 0)
    importlib.import_module("tessellate.entry.manager_private").scrub_private_leftovers(session)  # commits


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
