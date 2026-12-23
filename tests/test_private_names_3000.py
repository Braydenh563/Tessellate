"""The people and places read out of a note leave the notebook with it (L-general-3000).

Making a note private took back which note named whom and left the names: the entity table is not sealed, and nothing
lists a name no note says, so it was only readable in the file. A name something readable still uses stays."""

from __future__ import annotations

import pytest

from tessellate.ai.entities import extract_entities_pass
from tessellate.core.database import AuditLog, Contact, Entity, EntityMention, Entry
from tessellate.entry import private_once
from tests.test_private_sealed_columns import _note, _on_disk, _privacy, signed_in  # noqa: F401  (the fixture signs in)

NAME = "Quillfeather"


@pytest.fixture
def named(session):
    def make(name, *notes, **more):
        entity = Entity(name=name, model="fake", **more)
        session.add(entity)
        session.flush()
        session.add_all(EntityMention(entity_id=entity.id, entry_id=note) for note in notes)
        session.commit()
        return entity.id

    return make


def _there(session, entity_id):
    session.expire_all()
    return session.get(Entity, entity_id) is not None


def test_a_name_only_the_private_note_said_goes_with_it(client, session, named):
    note = _note(client)
    entity = named(NAME, note, kind="person")
    _privacy(client, note, True)
    assert not _there(session, entity)
    assert not _on_disk(session)


def test_a_name_a_readable_note_still_says_stays_until_the_last_one_is_private(client, session, named):
    first, second = _note(client), _note(client)
    entity = named(NAME, first, second)
    _privacy(client, first, True)
    assert _there(session, entity)
    _privacy(client, second, True)
    assert not _there(session, entity)


def test_a_name_a_contact_in_another_space_keeps_stays(client, session, named):
    note = _note(client)
    entity = named(NAME, note)
    session.add(Contact(name=NAME, entity_id=entity, workspace_id="work"))
    session.commit()
    _privacy(client, note, True)
    assert _there(session, entity)


@pytest.mark.parametrize("edit", [
    lambda client, entity, other: client.patch(f"/entities/{entity}", json={"kind": "place"}),
    lambda client, entity, other: client.patch(f"/entities/{entity}", json={"name": "Ashcombe Hall"}),
    lambda client, entity, other: client.post(f"/entities/{entity}/names", json={"name": "Quill"}),
    lambda client, entity, other: client.post(f"/entities/{other}/merge", json={"into_id": entity}),
], ids=["kind", "name", "other name", "merge"])
def test_a_name_the_person_worked_on_stays(client, session, named, edit):
    note = _note(client)
    entity, other = named(NAME, note), named("Larkspur", note)
    done = edit(client, entity, other)
    assert done.status_code == 200, done.text
    _privacy(client, note, True)
    assert _there(session, entity)


def test_a_note_in_a_private_space_and_one_deleted_for_good_leave_no_name(client, session, named):
    space = client.post("/spaces", json={"name": "Shed"}).json()["id"]
    inside, gone = _note(client, space=space), _note(client)
    entities = named(NAME, inside), named("Larkspur", gone)
    made = client.put(f"/spaces/{space}/private", json={"private": True})
    assert made.status_code == 200, made.text
    binned = client.delete(f"/entries/{gone}")
    assert binned.status_code in (200, 204)
    assert _there(session, entities[1]), "in the bin it can still come back"
    purged = client.delete(f"/entries/{gone}/purge")
    assert purged.status_code in (200, 204)
    assert not _there(session, entities[0]) and not _there(session, entities[1])


def test_names_left_behind_before_this_are_cleared_once(client, session, named):
    note = _note(client)
    left, used = named(NAME), named("Larkspur", note)
    mark = session.query(AuditLog).filter_by(action=private_once.MARK[0], entity_type=private_once.MARK[1])
    mark.delete()
    session.commit()
    private_once.run(session)
    assert not _there(session, left) and _there(session, used)


def test_a_note_made_private_while_the_model_reads_it_gives_no_names(client, session):
    note = _note(client, "Tea with somebody from the pottery club on Thursday.")

    class Models:
        def utility_model(self):
            return "fake"

    class Slow:
        def chat(self, *_args, **_kwargs):
            _privacy(client, note, True)
            return {"content": f"{NAME}|person"}

    session.expire_all()
    extract_entities_pass(session, Models(), Slow())
    session.expire_all()
    assert session.get(Entry, note).is_private
    assert not _on_disk(session)
    assert not session.query(EntityMention).count()
