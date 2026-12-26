"""The pass over a notebook from before names were sealed with their contact (`entry/private_once.py`): what it takes,
what it leaves, with the vault locked, stopped half way and run twice; and the schema it finds."""

from __future__ import annotations

import sqlite3
from datetime import datetime

import pytest

from tests.test_contact_sources_1226 import _state
from tests.test_other_names_1222 import _contact, _match_now, _note  # noqa: F401 - the fixture
from tessellate.core import deps, vault
from tessellate.core.database import Contact, Entity, EntityMention, Entry, JobRunLog
from tessellate.core.database_manager import DatabaseManager
from tessellate.core.database_models_more import AuditLog
from tessellate.entry import private_once
from tessellate.entry.bin import including_binned
from tessellate.repo import other_names

THEN = datetime(2025, 3, 1, 9)


def _old_notebook(session):
    """As the code before this left one: nobody's maker kept, private contacts' people still in the plain table."""

    def person(name, at=THEN, **more):
        session.add(row := Entity(name=name, kind="person", **{"model": "local", "created_at": at, **more}))
        session.flush()
        return row

    def contact(name, entity, **more):
        session.add(row := Contact(name=name, entity_id=entity.id if entity else None, created_at=THEN, **more))
        session.flush()
        return row

    def named(entity, text, **more):
        session.add(note := Entry(content=text, created_at=THEN, **more))
        session.flush()
        session.add(EntityMention(entity_id=entity.id, entry_id=note.id, created_at=THEN))

    contact("Tom Bright", tom := person("Tom Bright"), is_private=True, deleted_at=THEN)
    contact("Ivo Marsh", person("Ivo Marsh", at=datetime(2020, 1, 1), model="m"), is_private=True)
    contact("Priya Nair", person("Priya Nair", aliases=["Pip"]), is_private=True)
    keep = person("Ann Lee", aliases=["Annie", "Anna Leigh"])
    contact("Ann Lee", keep, is_private=True)
    contact("Anna Leigh", person("Anna Leigh", merged_into=keep.id))
    contact("Zed Quay", zed := person("Zed Quay", aliases=["Zeddy"]), is_private=True)
    contact("Jane Doe", person("Mum", aliases=["Mam"]))
    leeds = person("Leeds", model="m")
    session.add(AuditLog(action="entity_edited", entity_type="entity", entity_id=leeds.id, detail=""))
    named(tom, "Somebody rang")
    named(keep, "Anna Leigh rang")
    named(zed, "Zed Quay rang", entities_extracted_at=THEN)
    session.add_all(AuditLog(action=a, entity_type=t, entity_id=0, detail="") for a, t in [private_once.MARK])
    session.add(JobRunLog(run_id="r", kind="studio", title="Overview of the garden plan", label="Garden", lines=[{"text": "one"}], started=1, ended=2, logged_at=THEN))
    session.commit()


def _all(session):
    session.expire_all()
    with including_binned(session):
        rows = [(c.id, c.name, c.is_private, c.entity_id, c.details) for c in session.query(Contact).order_by(Contact.id)]
    return _state(session)[0], _state(session)[2], rows


def _plain_names(session):
    session.expire_all()
    return {name for e in session.query(Entity) for name in (e.name, *(e.aliases or [])) if name}


def test_the_pass_takes_what_sealed_contacts_left_and_nothing_else(client, session, unlocked_vault, monkeypatch):
    _old_notebook(session)
    before = _all(session)
    with monkeypatch.context() as locked:
        locked.setattr(vault, "key", lambda: None)
        private_once.run(session)
        assert _all(session) == before, "locked, it changes nothing and leaves itself for later"

    real, sealed = other_names.seal, []

    def stops(session, contact):
        sealed.append(contact.id)
        if len(sealed) == 3:
            raise RuntimeError("the vault locked")
        real(session, contact)

    with monkeypatch.context() as half:
        half.setattr(other_names, "seal", stops)
        with pytest.raises(RuntimeError):
            private_once.run(session)
    session.rollback()
    assert _all(session) == before, "stopped half way, none of it is kept"

    private_once.run(session)
    session.commit()
    done = _all(session)
    #: Zed is in an open note a model read. Anna's contact is open, and nobody knows which of the two "Annie" came
    #: with, so it stays. The rest is in the sealed rows alone.
    assert _plain_names(session) == {"Anna Leigh", "Annie", "Zed Quay", "Mum", "Mam", "Leeds"}
    with including_binned(session):
        rows = {c.name: other_names.sealed_names(c) for c in session.query(Contact)}
    assert rows["Priya Nair"] == ["Pip"] and rows["Ann Lee"] == [] and rows["Zed Quay"] == ["Zeddy"]
    assert session.query(JobRunLog).one().title == "Overview of the garden plan", "the older pass is not run again"

    private_once.run(session)
    assert _all(session) == done
    session.query(AuditLog).filter(AuditLog.action == private_once.NAMES_MARK[0]).delete()
    session.commit()
    private_once.run(session)
    assert _all(session) == done, "and run from the start it finds nothing to do"


def test_a_notebook_without_the_columns_keeps_every_row(client, session, unlocked_vault, tmp_path):
    _note(client, "Tom Bright rang")
    _contact(client, "Tom Bright")
    session.close()
    old = tmp_path / "old.db"
    with sqlite3.connect(next(deps.get_config().data_dir.glob("*.db"))) as now, sqlite3.connect(old) as then:
        now.backup(then)
        for table, column in (("entities", "made_by"), ("entities", "names_from"), ("entity_mentions", "found_by")):
            then.execute(f"ALTER TABLE {table} DROP COLUMN {column}")
    for _ in range(2):
        manager = DatabaseManager(old)
        with manager.session() as opened:
            assert [(m.entity_id, m.entry_id, m.found_by) for m in opened.query(EntityMention)] == [(1, 1, None)]
            assert [(e.name, e.made_by, e.names_from) for e in opened.query(Entity)] == [("Tom Bright", None, None)]
        manager.engine.dispose()
