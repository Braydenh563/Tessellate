"""Guarding a private note's words never changes or deletes what a person wrote or made (review, 2026-12-22):
only the app's own shapes are replaced, what was replaced comes back, and only a contact's own person goes."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
from sqlalchemy import select

from tests._app_js import all_js_text
from tessellate.core import vault
from tessellate.core.database import AuditLog, Contact, Entity, Reminder

PLACEHOLDER = "Follow up on a private note"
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


@pytest.mark.parametrize("words", OWN)
def test_sealing_a_note_leaves_the_persons_own_reminder(client, session, words):
    note = _note(client)
    made = _remind(client, note["id"], words, description=words)
    _privacy(client, note["id"], True)
    assert _row(session, made) == (words, words)


@pytest.mark.parametrize(
    "words",
    [f"Follow up: {NOTE[:39]}…", f"Follow up: {NOTE[:60].strip()}", "Follow up: Call the vet Friday", NOTE],
)
def test_the_apps_own_shape_is_replaced_and_comes_back(client, session, words):
    note = _note(client)
    made = _remind(client, note["id"], words, description=NOTE)
    _privacy(client, note["id"], True)
    assert _row(session, made) == (PLACEHOLDER, "")
    _privacy(client, note["id"], False)
    assert _row(session, made) == (words, NOTE)


def test_a_reminder_rewritten_after_sealing_is_not_put_back(client, session):
    note = _note(client)
    made = _remind(client, note["id"], NOTE)
    _privacy(client, note["id"], True)
    answer = client.put(f"/reminders/{made}", json={"text": "Ring the clinic"})
    assert answer.status_code == 200
    _privacy(client, note["id"], False)
    assert _row(session, made)[0] == "Ring the clinic"


@pytest.mark.parametrize("words", OWN)
def test_editing_a_reminder_on_a_private_note_keeps_the_persons_words(client, session, words):
    note = _note(client, private=True)
    made = _remind(client, note["id"], "placeholder")
    put = client.put(f"/reminders/{made}", json={"text": words, "description": words})
    assert put.status_code == 200, put.text
    assert _row(session, made) == (words, words)


def test_editing_a_reminder_to_the_apps_shape_replaces_it(client, session):
    note = _note(client, private=True)
    made = _remind(client, note["id"], "placeholder")
    answer = client.put(f"/reminders/{made}", json={"text": NOTE})
    assert answer.json()["text"] == PLACEHOLDER


def test_a_locked_follow_up_is_asked_about_not_replaced(client, session):
    note = _note(client, private=True)
    vault.close()
    body = {"text": "Follow up with Dr Lee on Tuesday", "entry_id": note["id"], "due_at": "2099-01-01T09:00:00Z"}
    made = client.post("/reminders", json=body)
    assert made.status_code == 201 and made.json()["text"] == body["text"], made.text
    refused = client.post("/reminders", json={**body, "text": "Follow up: the scan"})
    assert refused.status_code == 409 and "Unlock the app first" in refused.json()["detail"], refused.text


def test_an_action_item_on_a_private_note_makes_one_reminder(client, session):
    note = _note(client, content="# Meeting\n\n- [ ] Email Quillfeather tomorrow at 9am", private=True)
    line = client.get(f"/entries/{note['id']}/meeting").json()["actions"][0]["line"]
    first = client.post(f"/entries/{note['id']}/meeting/remind", json={"line": line})
    second = client.post(f"/entries/{note['id']}/meeting/remind", json={"line": line})
    assert first.status_code == 201, first.text
    assert first.json()["text"] == PLACEHOLDER
    assert second.json()["id"] == first.json()["id"]
    assert client.get(f"/entries/{note['id']}/meeting").json()["actions"][0]["reminder_id"] == first.json()["id"]
    _privacy(client, note["id"], False)
    assert _row(session, first.json()["id"])[0] == "Email Quillfeather tomorrow at 9am"


def test_a_suggestion_taken_from_a_note_is_replaced_when_it_is_sealed_unless_edited(client, session):
    note = _note(client)
    taken = _remind(client, note["id"], "pick up the kids", from_note=True)
    edited = _remind(client, note["id"], "pick up the kids", from_note=True)
    client.put(f"/reminders/{edited}", json={"text": "collect them at 3"})
    _privacy(client, note["id"], True)
    assert _row(session, taken)[0] == PLACEHOLDER
    assert _row(session, edited)[0] == "collect them at 3"
    _privacy(client, note["id"], False)
    assert _row(session, taken)[0] == "pick up the kids"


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
    assert session.get(Entity, entity.id).aliases == ["Auntie O"]
    assert session.get(Contact, made["id"]).entity_id == entity.id


@pytest.mark.parametrize("change", [{"aliases": ["Auntie O"]}, {"kind": "organisation"}, {"name": "Orla V"}])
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
    assert [_row(session, r.id)[0] for r in old] == [PLACEHOLDER, "Call the vet about it"]
    assert session.get(Entity, made["entity_id"]) is None
    assert session.get(Entity, theirs.id) is not None
    session.add(Reminder(text=NOTE, entry_id=note["id"], due_at=datetime(2099, 1, 1, tzinfo=timezone.utc)))
    session.commit()
    private_once.run(session)
    assert session.scalars(select(Reminder.text).where(Reminder.text == NOTE)).all() == [NOTE]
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
        "sourceFields.from_note_id = from",  # a saved selection
        "from_note: Boolean(entryId)",  # a selection's reminder
        "from_note: Boolean(state.opts.entryId)",  # a suggested reminder
        "from_note_id: draftFromNote",  # the desk's translation
        "sourceEntryIds: [draftFromNote, ...draftSources.map((s) => Number(s.id))].filter(Boolean)",
        "source_entry_ids: extractProposal.source_entry_ids",
        "createDocumentNamed(entry.is_private ? \"\" : entry.content.trim().slice(0, 60), entry.id)",
        "from_note_id: fromNoteId",
        "appendSelectionToNote(text, { from: noteId })",
        "appendSelectionToNote(text, { jump: false, from: draftFromNote })",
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
        "noteIdOf(node && (node.nodeType === 1 ? node : node.parentElement));",
    ],
)
def test_every_surface_showing_a_note_says_which(marks):
    assert marks in all_js_text()
