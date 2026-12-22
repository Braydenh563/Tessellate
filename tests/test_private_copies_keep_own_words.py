"""Guarding a private note's words never changes or deletes what a person wrote or made (review, 2026-12-22):
only the app's own shapes are replaced, what was replaced comes back, and only a contact's own person goes."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
from sqlalchemy import select

from tests._app_js import all_js_text
from sqlalchemy import text as sql
from tessellate.core import crypto, vault
from tessellate.core.database import AuditLog, Contact, Entity, Reminder

NOTE = "Call the vet Friday about Quillfeather and pick up the kids from school. Mum is ill, ring her tonight."
OWN = [
    "Ring",
    "Call the vet about it",
    "Follow up with mum",
    "Remember to pick up the kids from school",
    "Follow up with Dr Lee on Tuesday",
    "Call the vet Friday",
    "pick up the kids from school",
    "Follow up: mum",
]


@pytest.fixture(autouse=True)
def open_vault(session):
    vault.close()
    vault.create(session, "test-passphrase")
    session.commit()
    yield
    vault.close()


def _note(client, content=NOTE, private=False):
    note = client.post("/entries", json={"content": content}).json()
    if private:
        _privacy(client, note["id"], True)
    return note


def _privacy(client, entry_id, private):
    done = client.post(f"/entries/{entry_id}/privacy", json={"private": private})
    assert done.status_code == 200, done.text


def _remind(client, note_id, words, **more):
    made = client.post("/reminders", json={"text": words, "entry_id": note_id, "due_at": "2099-01-01T09:00:00Z", **more})
    assert made.status_code in (200, 201), made.text
    return made.json()["id"]


def _row(session, reminder_id):
    session.expire_all()
    row = session.get(Reminder, reminder_id)
    return row.text, row.description or ""


def _sealed(session, reminder_id):
    """Whether the words are ciphertext in the table."""
    held = session.execute(sql("SELECT text FROM reminders WHERE id = :i"), {"i": reminder_id}).scalar()
    return crypto.is_encrypted(held)


def _contact(client, name="Orla Vance", **more):
    made = client.post("/contacts", json={"name": name, **more})
    assert made.status_code in (200, 201), made.text
    return made.json()


def _contact_privacy(client, contact_id, private=True):
    done = client.post(f"/contacts/{contact_id}/privacy", json={"private": private})
    assert done.status_code == 200, done.text


def test_a_person_older_than_the_contact_is_not_deleted(client, session):
    entity = Entity(name="Orla Vance", kind="person", aliases=["Auntie O"], model="local")
    session.add(entity)
    session.commit()
    made = _contact(client)
    _contact_privacy(client, made["id"])
    session.expire_all()
    assert session.get(Entity, entity.id) is not None, "its other names wait in the sealed row, the person stays"
    _contact_privacy(client, made["id"], False)
    session.expire_all()
    assert session.get(Entity, entity.id).aliases == ["Auntie O"]
    assert session.get(Contact, made["id"]).entity_id == entity.id


@pytest.mark.parametrize("change", [{"kind": "organisation"}, {"name": "Orla V"}])
def test_a_person_worked_on_since_the_contact_made_it_stays(client, session, change):
    made = _contact(client)
    entity = session.get(Entity, made["entity_id"])
    for name, value in change.items():
        setattr(entity, name, value)
    session.commit()
    _contact_privacy(client, made["id"])
    session.expire_all()
    assert session.get(Entity, made["entity_id"]) is not None


def test_a_person_another_spaces_contact_uses_stays(client, session):
    made = _contact(client)
    session.add(Contact(name="Orla", entity_id=made["entity_id"], workspace_id="elsewhere"))
    session.commit()
    _contact_privacy(client, made["id"])
    session.expire_all()
    assert session.get(Entity, made["entity_id"]) is not None


def test_making_the_contact_readable_links_the_person_again(client, session):
    made = _contact(client)
    _contact_privacy(client, made["id"])
    assert session.scalars(select(Entity).where(Entity.name == "Orla Vance")).all() == []
    _contact_privacy(client, made["id"], False)
    session.expire_all()
    contact = session.get(Contact, made["id"])
    assert session.get(Entity, contact.entity_id).name == "Orla Vance"


def test_the_one_pass_changes_only_what_is_provably_the_apps(client, session):
    from tessellate.entry import private_once

    note = _note(client, private=True)
    old = [Reminder(text=words, entry_id=note["id"], due_at=datetime(2099, 1, 1, tzinfo=timezone.utc)) for words in (NOTE, "Call the vet about it")]
    session.add_all(old)
    session.commit()
    #: As the older code left them: a sealed contact whose person was made with it, and one older than it.
    made = _contact(client)
    theirs = Entity(name="Ivo Marsh", kind="person", model="local", created_at=datetime(2020, 1, 1))
    session.add(theirs)
    session.commit()
    kept = _contact(client, name="Ivo Marsh")
    for contact_id in (made["id"], kept["id"]):
        contact = session.get(Contact, contact_id)
        contact.is_private, contact.made_entity_id = True, None
    session.commit()
    private_once.run(session)
    assert all(_sealed(session, r.id) for r in old), "sealed as making the note private now seals them"
    assert [r.text for r in (session.expire_all(), *old)[1:]] == [NOTE, "Call the vet about it"], "and no word is replaced"
    assert session.get(Entity, made["entity_id"]) is None
    assert session.get(Entity, theirs.id) is not None
    session.add(Reminder(text=NOTE, entry_id=note["id"], due_at=datetime(2099, 1, 1, tzinfo=timezone.utc)))
    session.commit()
    private_once.run(session)
    assert len(session.scalars(select(AuditLog).where(AuditLog.action == "backfilled")).all()) == 1


def test_a_document_can_be_started_for_a_private_note(client, session):
    note = _note(client, private=True)
    made = client.post("/documents", json={"title": "Vet", "content": "", "from_note_id": note["id"]})
    assert made.status_code == 201, made.text


def test_extract_commit_refuses_a_private_source(client, session):
    note = _note(client, private=True)
    body = {"notes": [{"ref": "a", "content": "Quillfeather"}], "source_entry_ids": [note["id"]]}
    answer = client.post("/entries/extract/commit", json=body)
    assert answer.status_code == 422


@pytest.mark.parametrize(
    "sends",
    [
        "from_note_id: entry.id",  # duplicate
        'sourceFields[typeof from === "string" ? "from_file" : "from_note_id"] = from;',  # a saved selection
        "from_note_id: draftFromNote",  # the desk's translation
        "sourceEntryIds: [draftFromNote, ...draftSources.map((s) => s.id)].filter(Boolean)",
        "source_entry_ids: extractProposal.source_entry_ids",
        "createDocumentNamed(entry.is_private ? \"\" : entry.content.trim().slice(0, 60), entry.id)",
        "from_note_id: fromNoteId",
        "appendSelectionToNote(text, { from: noteId })",
        "appendSelectionToNote(text, { jump: false, from: [draftFromNote, draftNoteId,",
        "from: block.classList.contains(\"is-full\") ? fromNote : noteIdOf(actions)",
        "draftFromNote = fromNote || null;",  # the one place the desk is replaced
        "fields[\"@desk-from\"]",  # kept with the desk's saved contents
    ],
)
def test_each_caller_says_which_note_the_words_came_from(sends):
    assert sends in all_js_text()


@pytest.mark.parametrize(
    "marks",
    [
        '.attr("data-note-id", (d) => d.entry_id)',
        '$("graph-popup").dataset.noteId = node.id;',
        "card.dataset.noteId = item.id",
        "li.dataset.noteId = row.id",
        "panel.dataset.noteId = source.noteId",
        "openedFrom: lb.opener",
        "const noteId = noteIdOf(at) ?? ((stage?.url || stage?._src || \"\").split(\"?\")[0] || null);",
    ],
)
def test_every_surface_showing_a_note_says_which(marks):
    assert marks in all_js_text()


def test_a_private_notes_reminders_are_sealed_binned_ones_too_and_come_back(client, session):
    note = _note(client)
    kept, binned = _remind(client, note["id"], NOTE), _remind(client, note["id"], "Ring Dr Lee")
    gone = client.delete(f"/reminders/{binned}")
    assert gone.status_code in (200, 204)
    _privacy(client, note["id"], True)
    assert _sealed(session, kept) and _sealed(session, binned)
    _privacy(client, note["id"], False)
    assert not _sealed(session, kept) and not _sealed(session, binned)
    assert _row(session, kept)[0] == NOTE


@pytest.mark.parametrize("also", [[], ["O. Vance"]])
def test_sealing_a_contact_leaves_no_plain_name_of_the_person_it_made(client, session, also):
    made = _contact(client)
    for name in also:
        done = client.post(f"/contacts/{made['id']}/names", json={"name": name})
        assert done.status_code == 200, done.text
    _contact_privacy(client, made["id"])
    held = session.execute(sql("SELECT name, coalesce(aliases, '') FROM entities")).all()
    assert not [row for row in held if "Vance" in row[0] + row[1]]
    _contact_privacy(client, made["id"], False)
    session.expire_all()
    contact = session.get(Contact, made["id"])
    person = session.get(Entity, contact.entity_id)
    assert person is not None and person.name == "Orla Vance" and (person.aliases or []) == also


def test_a_reminder_made_on_a_private_note_leaves_no_clear_copy_of_its_words(client, session):
    note = _note(client, private=True)
    made = _remind(client, note["id"], "Ask about Quillfeather dosage", description="Larkspur too")
    changed = client.put(f"/reminders/{made}", json={"text": "Ask about Ashcombe dosage"})
    assert changed.status_code == 200, changed.text
    session.expire_all()
    tables = [r[0] for r in session.execute(sql("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"))]
    found = []
    for table in tables:
        for column in [r[1] for r in session.execute(sql(f'PRAGMA table_info("{table}")'))]:
            for word in ("Quillfeather", "Larkspur", "Ashcombe"):
                query = sql(f'SELECT 1 FROM "{table}" WHERE CAST("{column}" AS TEXT) LIKE :w LIMIT 1')
                if session.execute(query, {"w": f"%{word}%"}).first():
                    found.append(f"{table}.{column}: {word}")
    assert not found
