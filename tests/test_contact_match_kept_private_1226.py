"""The no-model match of contacts to notes, after its review: it takes no `@` mention away, a contact in a private space
is matched to nothing, sealing one leaves no plain copy of its name, and neither a save nor housekeeping pays for the
size of the address book."""

from __future__ import annotations

from datetime import timedelta

import pytest

from tests._clock import SUITE_NOW, pin_clock
from tests.test_other_names_1222 import _contact, _database_text, _match_now, _note, _notes_of, _ok  # noqa: F401 - the fixture
from tests.test_private_spaces_round2 import _in, _lock, _signed_in, _space, _unlock
from tessellate.ai.tools import tool_contacts
from tessellate.ai.tools._common import ToolError
from tessellate.core import deps, jobs, passes, vault
from tessellate.core.database import Contact, Entity, EntityMention, Entry, Space, impersonate_workspace
from tessellate.core.database_models_more import AuditLog
from tessellate.entry import manager, name_matching, names_let_go, people
from tessellate.repo import audit as audit_rows
from tessellate.repo import promises as promise_rows


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


def _people(session):
    session.expire_all()
    return sorted(name for (name,) in session.query(Entity.name))


def _named(session):
    """The notes anybody is said to be in."""
    session.expire_all()
    return {row[0] for row in session.query(EntityMention.entry_id)}


def _remind(client, text="Call Tom Bright", **extra):
    due = (SUITE_NOW + timedelta(hours=2)).isoformat()
    return _ok(client.post("/reminders", json={"text": text, "due_at": due, **extra}), 201)["id"]


def _seal(client, contact, private=True):
    _ok(client.post(f"/contacts/{contact['id']}/privacy", json={"private": private}))


def _move(client, contact, space, **extra):
    return _ok(client.post(f"/spaces/{space}/move", json={"kind": "contact", "ids": [contact["id"]], "from": {}, **extra}))


# ---- an @ mention is kept ----------------------------------------------------------------------------------------


def test_a_save_that_does_not_read_mentions_keeps_the_ones_the_note_makes(client, session):
    tom = _contact(client, "Tom Bright")
    note = _note(client, "Lunch with @Tom on Friday")
    assert _notes_of(session, tom["entity_id"]) == {note}
    manager.update_entry(session, session.get(Entry, note), content="Lunch with @Tom on Saturday")
    assert _notes_of(session, tom["entity_id"]) == {note}, "a writer that is not the edit route"
    _ok(client.put(f"/entries/{note}", json={"content": "Lunch with @Tom on Sunday"}))
    manager.record_dates(session, session.get(Entry, note))
    session.commit()
    assert _notes_of(session, tom["entity_id"]) == {note}, "read for its dates again"
    manager.update_entry(session, session.get(Entry, note), content="Lunch with nobody")
    assert _notes_of(session, tom["entity_id"]) == set(), "and gone when the note no longer makes it"


def test_renaming_a_linked_note_keeps_the_mentions_in_the_notes_it_rewrites(client, session):
    tom = _contact(client, "Tom Bright")
    target = _note(client, "Garden plan\nbeds")
    note = _note(client, "Lunch with @Tom, see [[Garden plan]]")
    _ok(client.put(f"/entries/{target}", json={"content": "Allotment plan\nbeds"}))
    _ok(client.post(f"/entries/{target}/wiki-rename", json={"old": "Garden plan", "preview": False}))
    session.expire_all()
    assert "[[Allotment plan]]" in session.get(Entry, note).content
    assert _notes_of(session, tom["entity_id"]) == {note}


# ---- a private space's contact is matched to nothing ---------------------------------------------------------------


def test_a_contact_moved_into_a_private_space_leaves_no_name_and_is_matched_to_nothing(client, session):
    _signed_in(client)
    _unlock(client)
    _note(client, "Tom Bright rang")
    tom = _contact(client, "Tom Bright")
    space = _space(client)
    _move(client, tom, space)
    assert _people(session) == [] and _named(session) == set(), "its name and its matches went with it"
    _note(client, "Tom Bright rang again")
    _remind(client)
    assert passes.join_contacts_to_notes() == 0
    assert _people(session) == [] and _named(session) == set() and _ok(client.get("/reminders/briefs")) == {}


def test_a_contact_moved_out_again_is_matched_again(client, session):
    _signed_in(client)
    _unlock(client)
    note, at = _note(client, "Tom Bright rang"), _note(client, "Lunch with @Tom")
    tom = _contact(client, "Tom Bright")
    space = _space(client)
    _move(client, tom, space)
    _move(client, tom, "default", keep_private=False)
    assert _people(session) == ["Tom Bright"] and _named(session) == {note, at}


@pytest.mark.parametrize("locked", [False, True])
def test_a_private_spaces_contact_whose_name_the_notes_gave_is_matched_on_no_path(client, session, locked):
    _signed_in(client)
    _unlock(client)
    person = Entity(name="Tom Bright", kind="person", model="m")
    session.add(person)
    session.commit()
    space = _space(client)
    _ok(client.post("/contacts", json={"name": "Tom Bright"}, headers=_in(space)), 201)
    if locked:
        _lock(client)
    _note(client, "Tom Bright rang")
    reminder = _remind(client)
    assert passes.join_contacts_to_notes() == 0 and name_matching.match_all([person.id]) == 0
    assert _named(session) == set()
    # A model that read the note names the person; the brief still does not offer a private contact's.
    session.add(EntityMention(entity_id=person.id, entry_id=session.query(Entry.id).first()[0]))
    session.commit()
    assert _ok(client.get("/reminders/briefs")) == {} and _ok(client.get(f"/reminders/{reminder}/brief"))["names"] == []


def test_a_name_given_to_a_locked_spaces_person_is_refused_not_written_plain(client, session):
    _signed_in(client)
    _unlock(client)
    person = Entity(name="Tom Bright", kind="person", model="m")
    session.add(person)
    note = _note(client, "Tom Bright rang")
    session.flush()
    session.add(EntityMention(entity_id=person.id, entry_id=note))
    session.commit()
    space = _space(client)
    _ok(client.post("/contacts", json={"name": "Tom Bright"}, headers=_in(space)), 201)
    _lock(client)
    answer = client.post(f"/entities/{person.id}/names", json={"name": "Tommo"})
    session.expire_all()
    assert answer.status_code == 409 and not session.get(Entity, person.id).aliases


def test_contacts_imported_into_a_private_space_are_matched_to_nothing(client, session):
    _signed_in(client)
    _unlock(client)
    _note(client, "Tom Bright rang")
    space = _space(client)
    card = "BEGIN:VCARD\nVERSION:3.0\nFN:Tom Bright\nEND:VCARD\n"
    made = _ok(client.post("/contacts/vcf/import", files={"file": ("a.vcf", card, "text/vcard")}, headers=_in(space)))
    assert len(made["added"]) == 1 and _people(session) == [] and _named(session) == set()


# ---- sealing leaves no plain name ----------------------------------------------------------------------------------


def _gone(session):
    assert _people(session) == [] and session.query(EntityMention).count() == 0
    contact = session.query(Contact).one()
    assert contact.entity_id is None


def test_a_contact_made_private_then_its_note_leaves_no_plain_name(client, session, unlocked_vault):
    note = _note(client, "Tom Bright rang")
    tom = _contact(client, "Tom Bright")
    _seal(client, tom)
    _gone(session)
    _ok(client.post(f"/entries/{note}/privacy", json={"private": True}))
    _gone(session)
    assert "Tom Bright" not in _database_text()


def test_a_binned_note_does_not_hold_a_private_contacts_name(client, session, unlocked_vault):
    note = _note(client, "Tom Bright rang")
    tom = _contact(client, "Tom Bright")
    _ok(client.delete(f"/entries/{note}"))
    _seal(client, tom)
    _gone(session)


@pytest.mark.parametrize("goes", ["private", "purged"])
def test_the_name_a_model_read_goes_with_the_last_note_that_says_it(client, session, unlocked_vault, goes):
    """The person stays while an open note a model read names them; the private contact is no reason to keep it."""
    note = _note(client, "Tom Bright rang")
    session.add(person := Entity(name="Tom Bright", kind="person", model="m"))
    session.flush()
    session.add(EntityMention(entity_id=person.id, entry_id=note))
    session.get(Entry, note).entities_extracted_at = SUITE_NOW.replace(tzinfo=None)
    session.commit()
    tom = _contact(client, "Tom Bright")
    _seal(client, tom)
    assert _people(session) == ["Tom Bright"] and _named(session) == {note}, "the notes' own word is not taken back"
    if goes == "private":
        _ok(client.post(f"/entries/{note}/privacy", json={"private": True}))
    else:
        _ok(client.delete(f"/entries/{note}"))
        _ok(client.delete(f"/entries/{note}/purge"), 200)
    _gone(session)
    _seal(client, tom, private=False)
    assert _people(session) == ["Tom Bright"], "ordinary again, it has a person again"


@pytest.mark.parametrize("goes", ["private", "purged", "rewritten"])
def test_a_person_given_other_names_goes_with_the_last_note_that_says_the_name(client, session, unlocked_vault, goes):
    tom = _contact(client, "Tom Bright")
    _ok(client.post(f"/contacts/{tom['id']}/names", json={"name": "Brighty"}))
    note = _note(client, "Tom Bright rang")
    _seal(client, tom)
    assert _people(session) == ["Tom Bright"], "an open note says it"
    if goes == "private":
        _ok(client.post(f"/entries/{note}/privacy", json={"private": True}))
    elif goes == "purged":
        _ok(client.delete(f"/entries/{note}"))
        _ok(client.delete(f"/entries/{note}/purge"), 200)
    else:
        _ok(client.put(f"/entries/{note}", json={"content": "Somebody rang"}))
    _gone(session)
    _seal(client, tom, private=False)
    assert _people(session) == ["Tom Bright"] and _ok(client.get(f"/contacts/{tom['id']}"))["also_called"] == ["Brighty"]


def test_a_renamed_contacts_old_name_is_sealed_with_it(client, session, unlocked_vault):
    note = _note(client, "Tom Bright rang")
    tom = _contact(client, "Tom Bright")
    _ok(client.patch(f"/contacts/{tom['id']}", json={"name": "Thomas Bright"}))
    assert _notes_of(session, tom["entity_id"]) == {note}
    _seal(client, tom)
    _gone(session)
    assert _ok(client.get(f"/contacts/{tom['id']}"))["also_called"] == ["Tom Bright"]
    _ok(client.patch(f"/contacts/{tom['id']}", json={"name": "Thomas Q Bright"}))
    _gone(session)
    _seal(client, tom, private=False)
    assert _named(session) == {note} and "Tom Bright" in _ok(client.get(f"/contacts/{tom['id']}"))["also_called"]


def test_a_contact_pointed_at_somebody_else_leaves_its_own_name_behind_it(client, session, unlocked_vault):
    """Linked to another person, then made private: the person it had made held its name, and nothing used it."""
    _note(client, "Tom Bright rang")
    tom = _contact(client, "Tom Bright")
    session.add(other := Entity(name="T. B.", kind="person", model="m"))
    session.commit()
    _ok(client.patch(f"/contacts/{tom['id']}", json={"entity_id": other.id}))
    _seal(client, tom)
    assert "Tom Bright" not in _people(session)


def test_two_contacts_of_one_person_keep_the_match_while_one_is_open(client, session, unlocked_vault):
    note = _note(client, "Tom Bright rang")
    tom = _contact(client, "Tom Bright")
    session.add(Contact(name="Tom Bright", entity_id=tom["entity_id"]))
    session.commit()
    _seal(client, tom)
    assert _people(session) == ["Tom Bright"] and _named(session) == {note}


def test_a_binned_contact_does_not_come_back_as_somebody_else(client, session):
    """Its person went with the last note; a name made since must not be taken for it."""
    note = _note(client, "Tom Bright rang")
    tom = _contact(client, "Tom Bright")
    _ok(client.delete(f"/contacts/{tom['id']}"))
    _ok(client.delete(f"/entries/{note}"))
    _ok(client.delete(f"/entries/{note}/purge"), 200)
    names_let_go.let_go(session)
    session.add(Entity(name="Priya Nair", kind="person", model="m"))
    session.commit()
    _ok(client.post(f"/bin/contact/{tom['id']}/restore"))
    session.expire_all()
    back = session.get(Contact, tom["id"])
    assert session.get(Entity, back.entity_id).name == "Tom Bright"


# ---- what it costs --------------------------------------------------------------------------------------------------


def _book(session, people, notes):
    rows = [Entity(name=f"Person{i} Surname{i}", kind="person", model="local") for i in range(people)]
    session.add_all(rows)
    session.flush()
    session.add_all(Contact(name=e.name, entity_id=e.id, made_entity_id=e.id) for e in rows)
    session.add_all(Entry(content=f"note {i} about the kitchen" + (" and Person3 Surname3" if i == 7 else "")) for i in range(notes))
    session.commit()


def _statements(session, run):
    from sqlalchemy import event

    seen = []
    engine = session.get_bind()
    note = lambda conn, cursor, statement, *rest: seen.append(statement)  # noqa: E731
    event.listen(engine, "before_cursor_execute", note)
    try:
        run()
    finally:
        event.remove(engine, "before_cursor_execute", note)
    return seen


def test_housekeeping_reads_the_notes_once_and_not_again_until_something_changed(client, session):
    _book(session, 60, 30)
    first = _statements(session, lambda: passes.join_contacts_to_notes())
    assert len(first) < 25, f"{len(first)} statements: one reading for everybody, not one each"
    assert len(_named(session)) == 1
    again = _statements(session, lambda: passes.join_contacts_to_notes())
    assert not [s for s in again if "entries.content" in s], "nothing new, so no note is read"
    session.query(EntityMention).delete()
    session.commit()
    assert passes.join_contacts_to_notes() == 1, "a match gone missing is something new"
    session.add(Entry(content="Person4 Surname4 rang"))
    session.commit()
    assert passes.join_contacts_to_notes() == 1


def test_housekeeping_finishes_a_match_that_was_stopped_part_way(client, session):
    _book(session, 5, 0)
    session.add_all(Entry(content="Person1 Surname1 rang") for _ in range(6))
    session.commit()
    stops = iter([False, True])
    assert name_matching.match_missed(stop=lambda: next(stops, True), chunk=2) == 2
    assert passes.join_contacts_to_notes() == 4


def test_stop_is_heard_inside_the_step_and_said(client, session, monkeypatch):
    _book(session, 3, 3)
    monkeypatch.setattr(passes, "MAINTENANCE_STEPS", (passes._join_contacts,))
    asked = iter([False])
    monkeypatch.setattr(passes, "stop_requested", lambda kind: next(asked, True))
    passes._maintenance()
    run = _ok(client.get("/tasks"))["history"][0]
    assert "stopped after 0 of 1" in str(run)


def test_a_save_does_not_read_the_address_book(client, session):
    _book(session, 40, 1)
    entry = session.query(Entry).one()
    name_matching.read_note(session, entry)
    seen = _statements(session, lambda: name_matching.read_note(session, entry))
    assert len(seen) <= 3 and not [s for s in seen if "entities.name" in s or "contacts.name" in s]


@pytest.mark.parametrize("change", ["contact", "nickname", "bulk", "private", "binned", "space", "rolled back"])
def test_the_names_a_save_looks_for_are_never_out_of_date(client, session, unlocked_vault, change):
    tom = _contact(client, "Tom Bright")
    _note(client, "Tom Bright rang")  # the names are read, and kept
    text, found = "Tom Bright came", False
    if change == "contact":
        text, found = "Priya Nair came", True
        _contact(client, "Priya Nair")
    elif change == "nickname":
        text, found = "Brighty came", True
        _ok(client.post(f"/contacts/{tom['id']}/names", json={"name": "Brighty"}))
    elif change == "bulk":
        text, found = "Zed Quay came", True
        session.query(Entity).filter(Entity.id == tom["entity_id"]).update({"name": "Zed Quay"})
        session.commit()
    elif change == "private":
        _seal(client, tom)
    elif change == "binned":
        _ok(client.delete(f"/contacts/{tom['id']}"))
    elif change == "space":
        session.query(Space).filter(Space.id == "default").update({"is_private": True})
        session.commit()
    else:
        found = True
        session.get(Entity, tom["entity_id"]).name = "Zed Quay"
        session.flush()
        name_matching.read_note(session, session.query(Entry).first())
        session.rollback()
    entry = Entry(content=text)
    session.add(entry)
    session.flush()
    name_matching.read_note(session, entry)
    session.flush()
    assert bool(session.query(EntityMention).filter(EntityMention.entry_id == entry.id).count()) is found


def test_an_imported_address_book_is_one_job(client, session, monkeypatch):
    queued = []
    monkeypatch.setattr(jobs, "enqueue", lambda kind, func, *args, **kwargs: queued.append((kind, args)) or 0)
    book = "".join(f"BEGIN:VCARD\nVERSION:3.0\nFN:Person{i} Surname{i}\nEND:VCARD\n" for i in range(50))
    made = _ok(client.post("/contacts/vcf/import", files={"file": ("a.vcf", book, "text/vcard")}))
    names = [args for kind, args in queued if kind == "names"]
    assert len(made["added"]) == 50 and len(names) == 1 and len(names[0][0]) == 50


def test_an_imported_contact_is_named_by_the_mentions_already_written(client, session, monkeypatch):
    note, at = _note(client, "Tom Bright rang"), _note(client, "Lunch with @Tom")
    walked = []
    monkeypatch.setattr(people, "adopt", lambda session, contact: walked.append(contact.id))
    card = "BEGIN:VCARD\nVERSION:3.0\nFN:Tom Bright\nEND:VCARD\n"
    _ok(client.post("/contacts/vcf/import", files={"file": ("a.vcf", card, "text/vcard")}))
    assert _named(session) == {note, at} and not walked, "read once for the whole book: one each took 12 s of 14 for 500"


# ---- archived notes ---------------------------------------------------------------------------------------------------


def test_a_brief_leaves_archived_notes_out_and_the_persons_page_does_not(client, session):
    kept, put_away = _note(client, "Tom Bright rang"), _note(client, "Tom Bright, the old quote")
    _ok(client.post(f"/entries/{put_away}/archive"))
    tom = _contact(client, "Tom Bright")
    reminder = _remind(client)
    assert _notes_of(session, tom["entity_id"]) == {kept, put_away}, "matched, so nothing is missing once it is out again"
    assert _ok(client.get("/reminders/briefs"))[str(reminder)]["notes"] == 1
    assert [n["id"] for n in _ok(client.get(f"/reminders/{reminder}/brief"))["notes"]] == [kept]
    assert {n["id"] for n in _ok(client.get(f"/contacts/{tom['id']}"))["named_in"]} == {kept, put_away}


# ---- a private space's contact outside it ----------------------------------------------------------------------------


@pytest.mark.parametrize("where, said", [("all", False), ("inside", True)])
def test_an_open_private_spaces_contact_is_named_only_inside_it(client, session, where, said):
    """With the private spaces open, every space's rows are in the view of them all: what a list says of an ordinary
    contact it must not say of these."""
    _signed_in(client)
    _unlock(client)
    space = _space(client)
    detail = {"kind": "email", "label": "", "value": "tom@brightworks.example"}
    tom = _ok(client.post("/contacts", json={"name": "Tom Bright", "birthday": "1980-12-27", "details": [detail]}, headers=_in(space)), 201)
    #: One beside him: ordinary in the view of all spaces, in his own space inside it.
    ann = {"name": "Ann Lee", "details": [{**detail, "value": "ann@brightworks.example"}]}
    other = _ok(client.post("/contacts", json=ann, headers=_in(space if said else "default")), 201)
    view = _in(space if said else "all")
    told = {
        "birthdays": client.get("/contacts/birthdays", params={"start": "2026-12-20", "end": "2026-12-31"}, headers=view).text,
        "export": client.get("/contacts/export.vcf", headers=view).text,
        "in common": str(_ok(client.get(f"/contacts/{other['id']}", headers=view))["in_common"]),
        "web": client.get("/graph/contacts", headers=view).text,
    }
    assert {what: "Tom Bright" in text for what, text in told.items()} == dict.fromkeys(told, said)
    with vault.acting_for(client.headers["X-Auth-Token"]), impersonate_workspace(session, space if said else "all"):
        assert ("Tom Bright" in promise_rows.people(session)) is said
        assert bool(audit_rows.feed_names(session, session.query(AuditLog).filter(AuditLog.entity_type == "contact", AuditLog.entity_id == tom["id"]).all())) is said
        if said:
            assert tool_contacts.find(session, "Tom Bright")["id"] == tom["id"]
        else:
            #: As for a name nobody has: "is private" told whoever asked for part of a name that there is one, and whose.
            with pytest.raises(ToolError, match="^I found no contact called “Tom Bright”$"):
                tool_contacts.find(session, "Tom Bright")


# ---- a name two contacts share ---------------------------------------------------------------------------------------


@pytest.mark.parametrize("how", ["bin", "rename"])
def test_a_name_two_contacts_share_is_neither_and_is_the_ones_again_when_the_other_goes(client, session, how):
    plain, meant = _note(client, "Tom Bright rang"), _note(client, "Tom Bright of Leeds rang, his nickname is Sparky")
    first = _contact(client, "Tom Bright")
    _ok(client.post(f"/contacts/{first['id']}/names", json={"name": "Sparky"}))
    assert _notes_of(session, first["entity_id"]) == {plain, meant}
    second = _contact(client, "Tom Bright")
    after = _note(client, "Tom Bright rang again")
    passes.join_contacts_to_notes()
    assert _notes_of(session, first["entity_id"]) == {meant}, "only the note with a name that is theirs alone"
    if how == "bin":
        gone = client.delete(f"/contacts/{second['id']}")
        assert gone.status_code in (200, 204)
        _ok(client.post(f"/bin/contact/{second['id']}/restore"))
        assert _notes_of(session, first["entity_id"]) == {meant}
        gone = client.delete(f"/contacts/{second['id']}")
        assert gone.status_code in (200, 204)
    else:
        _ok(client.patch(f"/contacts/{second['id']}", json={"name": "Tom Bridges"}))
    assert _notes_of(session, first["entity_id"]) == {plain, meant, after}


def test_a_contact_moved_into_a_private_space_is_scrubbed_from_the_file_and_its_log(client, session):
    """Sealing rewrites the row; the pages it was on stay in the database's log until that is emptied."""
    _signed_in(client)
    _unlock(client)
    tom = _contact(client, "Quillon Varga", description="keeps the zanzibar ledger")
    _ok(client.post(f"/contacts/{tom['id']}/names", json={"name": "Quillby"}))
    space = _space(client)
    session.close()  # an open read would hold the log's checkpoint back
    _move(client, tom, space)
    data_dir = deps.get_config().data_dir
    held = b"".join(path.read_bytes() for path in sorted(data_dir.glob("*.db*")))
    assert [word for word in (b"Quillon", b"zanzibar", b"Quillby") if word in held] == []


def test_a_join_undone_takes_back_the_mention_of_a_name_that_is_shared_again(client, session):
    note = _note(client, "Tom Bright rang")
    first, second = _contact(client, "Tom Bright"), _contact(client, "Tom Bright")
    assert _notes_of(session, first["entity_id"]) == set() == _notes_of(session, second["entity_id"])
    joined = _ok(client.post(f"/contacts/{first['id']}/join", json={"other_id": second["id"]}))
    session.expire_all()
    _ok(client.post(f"/contacts/{first['id']}/part", json=joined["joined"]))
    session.expire_all()
    everyone = session.query(EntityMention).filter_by(entry_id=note).all()
    assert everyone == [], [(m.entity_id, m.found_by) for m in everyone]
