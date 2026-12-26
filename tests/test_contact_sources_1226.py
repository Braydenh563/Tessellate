"""Who made a mention, a name and a person is recorded (`entry/name_sources.py`): what a contact brought goes with it,
and what a model or another contact brought stays. From the review of the no-model match, each case as it was found."""

from __future__ import annotations

import pytest

from tests._clock import SUITE_NOW, pin_clock
from tests.test_contact_match_kept_private_1226 import _move, _people, _seal
from tests.test_other_names_1222 import _contact, _database_text, _match_now, _note, _notes_of, _ok  # noqa: F401 - the fixture
from tests.test_private_spaces_round2 import _in, _lock, _signed_in, _space, _unlock
from tessellate.ai import entities as extraction
from tessellate.ai.tools import tool_contacts
from tessellate.ai.tools._common import ToolError
from tessellate.core import passes, vault
from tessellate.core.database import Contact, Entity, EntityMention, Entry
from tessellate.core.database_models_more import AuditLog
from tessellate.entry import names_let_go


@pytest.fixture
def suite_clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


class _Models:
    def utility_model(self):
        return "m"


def _model_reads(session, monkeypatch, *names):
    """The model reads every note it has not, and names these people in each."""
    monkeypatch.setattr(extraction, "suggest_entities_with_kinds", lambda content, model, client: [(n, "person") for n in names])
    extraction.extract_entities_pass(session, _Models(), None)
    session.expire_all()


def _state(session):
    session.expire_all()
    people = {e.id: e for e in session.query(Entity)}
    return (
        sorted((e.name, *sorted(e.aliases or [])) for e in people.values() if e.merged_into is None),
        sorted((c.id, people[c.entity_id].name if c.entity_id in people else None) for c in session.query(Contact)),
        sorted((people[m.entity_id].name, m.entry_id) for m in session.query(EntityMention)),
    )


def _name(client, contact, name):
    _ok(client.post(f"/contacts/{contact['id']}/names", json={"name": name}))


def _also(client, contact):
    return sorted(_ok(client.get(f"/contacts/{contact['id']}"))["also_called"])


def _point(client, contact, entity_id):
    _ok(client.patch(f"/contacts/{contact['id']}", json={"entity_id": entity_id}))


def _gone(client, contact, query=""):
    gone = client.delete(f"/contacts/{contact['id']}{query}")
    assert gone.status_code in (200, 204), gone.text


# ---- who found it (the real clock: a pinned one gives every row one time) ---------------------------------------


@pytest.mark.parametrize("then", ["second", "seal"])
def test_a_models_mention_is_never_taken_back_as_the_apps(client, session, monkeypatch, unlocked_vault, then):
    note = _note(client, "Tommy came round about the long lease of the house")
    _model_reads(session, monkeypatch, "Tom Bright")
    assert session.get(Entry, note).entities_extracted_at < session.query(EntityMention).one().created_at, "the read is stamped first"
    tom = _contact(client, "Tom Bright")
    if then == "second":
        _contact(client, "Tom Bright")
    else:
        _seal(client, tom)
    assert _notes_of(session, tom["entity_id"]) == {note}


def test_a_match_a_model_finds_too_is_the_models_from_then_on(client, session, monkeypatch, unlocked_vault):
    tom = _contact(client, "Tom Bright")
    note = _note(client, "Tom Bright came about the long lease of the house")
    _model_reads(session, monkeypatch, "Tom Bright")
    unread = _note(client, "Tom Bright came again")
    assert _notes_of(session, tom["entity_id"]) == {note, unread}
    _seal(client, tom)
    assert _notes_of(session, tom["entity_id"]) == {note}


def test_a_mention_nobody_can_account_for_is_kept(client, session, suite_clock, unlocked_vault):
    """A row from before it was kept, in a note a model has read."""
    note = _note(client, "Tom Bright rang")
    tom = _contact(client, "Tom Bright")
    session.query(EntityMention).update({"found_by": None})
    session.get(Entry, note).entities_extracted_at = SUITE_NOW.replace(tzinfo=None)
    session.commit()
    _seal(client, tom)
    assert _notes_of(session, tom["entity_id"]) == {note}


# ---- two contacts of one name, one person ----------------------------------------------------------------------------


@pytest.mark.parametrize("goes", ["sealed", "binned", "purged", "moved"])
def test_the_person_passes_to_the_contact_that_is_left(client, session, suite_clock, goes):
    _signed_in(client)
    _unlock(client)
    note = _note(client, "Tom Bright rang")
    _note(client, "Sparky rang")
    first, second = _contact(client, "Tom Bright"), _contact(client, "Tom Bright")
    _name(client, first, "Sparky")
    before = _state(session)
    if goes == "sealed":
        _seal(client, first)
    elif goes == "moved":
        _move(client, first, _space(client))
    else:
        _gone(client, first)
        if goes == "purged":
            _ok(client.delete(f"/contacts/{first['id']}/purge"))
    session.expire_all()
    assert session.get(Contact, second["id"]).entity_id == first["entity_id"]
    assert _notes_of(session, first["entity_id"]) == {note} and _also(client, second) == []
    later = _note(client, "Tom Bright rang again")
    assert _notes_of(session, first["entity_id"]) == {note, later}
    if goes == "purged":
        return
    _ok(client.put(f"/entries/{later}", json={"content": "Nobody rang"}))
    if goes == "sealed":
        _seal(client, first, private=False)
    elif goes == "moved":
        _move(client, first, "default", keep_private=False)
    else:
        _ok(client.post(f"/bin/contact/{first['id']}/restore"))
    passes.join_contacts_to_notes()
    assert _state(session) == before and _also(client, first) == ["Sparky"]


def test_the_second_of_a_name_sealed_leaves_the_name_to_the_first(client, session, suite_clock, unlocked_vault):
    note = _note(client, "Tom Bright rang")
    first, second = _contact(client, "Tom Bright"), _contact(client, "Tom Bright")
    assert _notes_of(session, first["entity_id"]) == set()
    _seal(client, second)
    assert _notes_of(session, first["entity_id"]) == {note}
    _seal(client, second, private=False)
    assert _notes_of(session, first["entity_id"]) == set(), "two of the name again"


def test_undoing_a_second_contact_of_a_name_gives_the_first_its_notes_back(client, session, suite_clock):
    _note(client, "Tom Bright rang")
    _contact(client, "Tom Bright")
    before = _state(session)
    _gone(client, _contact(client, "Tom Bright"), "?unmade=true")
    assert _state(session) == before


# ---- one person, two contacts -----------------------------------------------------------------------------------------


def _shared(client, session, into):
    """Tom Bright and Tommy Brightwell (also Sparky), merged either way."""
    notes = [_note(client, text) for text in ("Tom Bright rang", "Tommy Brightwell rang", "Sparky came over", "Tombo came over")]
    tom, tommy = _contact(client, "Tom Bright"), _contact(client, "Tommy Brightwell")
    _name(client, tommy, "Sparky")
    _name(client, tom, "Tombo")
    gone, keep = (tom, tommy) if into == "theirs" else (tommy, tom)
    _ok(client.post(f"/entities/{gone['entity_id']}/merge", json={"into_id": keep["entity_id"]}))
    return tom, tommy, keep["entity_id"], notes


@pytest.mark.parametrize("into", ["theirs", "own"])
def test_sealing_one_of_two_takes_only_the_names_it_brought(client, session, suite_clock, unlocked_vault, into):
    tom, tommy, person, notes = _shared(client, session, into)
    assert _notes_of(session, person) == set(notes)
    _seal(client, tom)
    assert _state(session)[0] == [("Tommy Brightwell", "Sparky")] and _also(client, tommy) == ["Sparky"]
    assert _notes_of(session, person) == {notes[1], notes[2]}
    assert _also(client, tom) == ["Tombo"]
    for row in session.query(AuditLog).filter(AuditLog.entity_type == "entity"):
        assert "Tombo" not in f"{row.detail} {row.payload}" and "Tom Bright" not in f"{row.detail} {row.payload}"
    _seal(client, tom, private=False)
    assert _state(session)[0] == [("Tom Bright", "Tombo"), ("Tommy Brightwell", "Sparky")]
    assert _state(session)[2] == sorted([("Tom Bright", notes[0]), ("Tom Bright", notes[3]), ("Tommy Brightwell", notes[1]), ("Tommy Brightwell", notes[2])])


def test_a_contact_pointed_elsewhere_leaves_a_shared_person_their_notes(client, session, suite_clock):
    tom, tommy, person, notes = _shared(client, session, "own")
    session.add(other := Entity(name="T.B.", kind="person", model="m"))
    session.commit()
    _point(client, tom, other.id)
    assert _notes_of(session, person) == set(notes)


# ---- no plain name is left ---------------------------------------------------------------------------------------------


def _model_found(session, client):
    note = _note(client, "Tom Bright rang")
    session.add(person := Entity(name="Tom Bright", kind="person", model="m"))
    session.flush()
    session.add(EntityMention(entity_id=person.id, entry_id=note, found_by="model"))
    session.get(Entry, note).entities_extracted_at = SUITE_NOW.replace(tzinfo=None)
    session.commit()
    return note


def _sealed_by_a_private_note(client, session):
    note = _model_found(session, client)
    tom = _contact(client, "Tom Bright")
    _ok(client.post(f"/entries/{note}/privacy", json={"private": True}))
    return tom


def _from_before_the_makers(client, session):
    tom = _contact(client, "Tom Bright")
    session.get(Contact, tom["id"]).made_entity_id = None
    session.query(Entity).update({"made_by": None})
    session.commit()
    return tom


def _worked_on(client, session):
    tom = _contact(client, "Tom Bright")
    _ok(client.patch(f"/entities/{tom['entity_id']}", json={"kind": "organisation"}))
    return tom


def _joined(client, session):
    other, tom = _contact(client, "Ann Lee"), _contact(client, "Tom Bright")
    _ok(client.post(f"/contacts/{tom['id']}/join", json={"other_id": other["id"]}))
    return tom


def _joined_and_parted(client, session):
    tom, other = _contact(client, "Tom Bright"), _contact(client, "Ann Lee")
    done = _ok(client.post(f"/contacts/{other['id']}/join", json={"other_id": tom["id"]}))
    _ok(client.post(f"/contacts/{other['id']}/part", json=done["joined"]))
    return tom


def _pointed_elsewhere(client, session, known=True):
    tom = _contact(client, "Tom Bright")
    _name(client, tom, "Brighty")
    session.add(other := Entity(name="T.B.", kind="person", model="m"))
    if not known:
        session.query(Entity).update({"made_by": None})
    session.commit()
    _point(client, tom, other.id)
    return tom


_WAYS = {
    "its only note went private first": _sealed_by_a_private_note,
    "made before the makers were kept": _from_before_the_makers,
    "worked on by hand": _worked_on,
    "joined into it": _joined,
    "joined and parted": _joined_and_parted,
    "pointed elsewhere": _pointed_elsewhere,
    "pointed elsewhere, not known": lambda client, session: _pointed_elsewhere(client, session, False),
}


@pytest.mark.parametrize("way", _WAYS)
def test_a_sealed_contacts_names_are_in_no_plain_row(client, session, suite_clock, unlocked_vault, way):
    tom = _WAYS[way](client, session)
    also = _also(client, tom)
    _seal(client, tom)
    text = _database_text()
    assert [name for name in ("Tom Bright", "Brighty", *also) if name != "T.B." and name in text] == []
    back = {"T.B."} if "elsewhere" in way else set()
    _seal(client, tom, private=False)
    assert set(also) - back <= set(_also(client, tom)) and "Tom Bright" in _database_text()
    assert len(_people(session)) == len(set(_people(session))) and "" not in _people(session)


def test_a_person_worked_on_keeps_the_work_through_a_sealing(client, session, suite_clock, unlocked_vault):
    tom = _worked_on(client, session)
    _seal(client, tom)
    assert _ok(client.get("/entities")) == []
    _seal(client, tom, private=False)
    session.expire_all()
    person = session.get(Entity, session.get(Contact, tom["id"]).entity_id)
    assert (person.id, person.name, person.kind) == (tom["entity_id"], "Tom Bright", "organisation")


def test_the_last_note_that_names_somebody_worked_on_takes_the_name_with_it(client, session, suite_clock, unlocked_vault):
    note = _model_found(session, client)
    tom = _contact(client, "Tom Bright")
    _ok(client.patch(f"/entities/{tom['entity_id']}", json={"name": "Tom Bright", "kind": "person"}))
    _seal(client, tom)
    assert _people(session) == ["Tom Bright"], "an open note says it"
    _ok(client.post(f"/entries/{note}/privacy", json={"private": True}))
    assert "Tom Bright" not in _database_text()


def test_a_sealed_contact_with_no_name_in_the_open_can_be_deleted_for_good(client, session, suite_clock, unlocked_vault):
    tom = _worked_on(client, session)
    _seal(client, tom)
    _gone(client, tom)
    _ok(client.delete(f"/contacts/{tom['id']}/purge"))
    assert _people(session) == []


# ---- nobody is told -----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("ref", ["tom", "brig", "Tom Bright"])
def test_chat_answers_for_a_private_contact_as_for_nobody(client, session, suite_clock, unlocked_vault, ref):
    tom = _contact(client, "Tom Bright")
    _seal(client, tom)
    with pytest.raises(ToolError) as told:
        tool_contacts.find(session, ref)
    assert str(told.value) == f"I found no contact called “{ref}”"
    other = _contact(client, "Tomas Brigham")
    if ref != "Tom Bright":
        assert tool_contacts.find(session, ref)["id"] == other["id"], "and is not counted between two"


def test_offers_and_the_at_list_say_nothing_of_a_locked_spaces_contact(client, session, suite_clock):
    _signed_in(client)
    _unlock(client)
    for name in ("Vexley Quennell", "Ada Marsh"):
        session.add(person := Entity(name=name, kind="person", model="m"))
        session.commit()
        for i in range(3):
            session.add(EntityMention(entity_id=person.id, entry_id=_note(client, f"{name} rang {i}"), found_by="model"))
            session.commit()
    _ok(client.post("/contacts", json={"name": "Vexley Quennell"}, headers=_in(_space(client))), 201)

    def told():
        return _ok(client.get("/contacts/offers")), [p["name"] for p in _ok(client.get("/contacts/people"))["people"]]

    offers, listed = told()
    assert [o["name"] for o in offers["offers"]] == listed == ["Ada Marsh"]
    _lock(client)
    #: Locked, neither names anybody without an open contact, so the one left out is not marked by being the only one
    #: (L-general-9500; until then the two answers were held equal, which left Vexley missing beside Ada).
    assert vault.key() is None and told() == ({"offers": []}, [])


# ---- Undo of a rename, the bin, start-up ----------------------------------------------------------------------------------


def test_a_rename_undone_leaves_nothing_of_the_new_name(client, session, suite_clock):
    _note(client, "Tom Bright rang")
    _note(client, "Thomas Bright rang")
    tom = _contact(client, "Tom Bright")
    before = _state(session)
    _ok(client.patch(f"/contacts/{tom['id']}", json={"name": "Thomas Bright"}))
    assert _state(session) != before
    _ok(client.patch(f"/contacts/{tom['id']}", json={"name": "Tom Bright"}))
    assert _state(session) == before


def test_a_rename_undone_with_two_of_the_name(client, session, suite_clock):
    note = _note(client, "Tom Bright rang")
    first, second = _contact(client, "Tom Bright"), _contact(client, "Tom Bright")
    before = _state(session)
    _ok(client.patch(f"/contacts/{second['id']}", json={"name": "Tom Bridges"}))
    assert _notes_of(session, first["entity_id"]) == {note}
    _ok(client.patch(f"/contacts/{second['id']}", json={"name": "Tom Bright"}))
    _note(client, "Tom Bright came")
    passes.join_contacts_to_notes()
    assert _state(session) == before, "the name is neither's again"


def test_a_name_given_by_hand_outlives_a_rename_undone(client, session, suite_clock):
    tom = _contact(client, "Tom Bright")
    _name(client, tom, "Thomas Bright")
    _ok(client.patch(f"/contacts/{tom['id']}", json={"name": "Thomas Bright"}))
    _ok(client.patch(f"/contacts/{tom['id']}", json={"name": "Tom Bright"}))
    assert _also(client, tom) == ["Thomas Bright"]


def test_a_note_out_of_the_bin_is_joined_to_who_it_names(client, session, suite_clock, unlocked_vault):
    note = _note(client, "Tom Bright rang")
    tom = _contact(client, "Tom Bright")
    _ok(client.delete(f"/entries/{note}"))
    _seal(client, tom)
    _seal(client, tom, private=False)
    _ok(client.post(f"/entries/{note}/restore"))
    session.expire_all()
    assert _notes_of(session, session.get(Contact, tom["id"]).entity_id) == {note}


@pytest.mark.filterwarnings("error")
def test_housekeeping_with_every_name_shared_asks_for_no_note(client, session, suite_clock):
    _note(client, "Tom Bright rang")
    _contact(client, "Tom Bright")
    _contact(client, "Tom Bright")
    assert passes.join_contacts_to_notes() == 0


def test_the_housekeeping_at_start_joins_contacts_to_notes_and_can_be_stopped(client, session, monkeypatch):
    from tessellate.api import app as application

    session.add(person := Entity(name="Tom Bright", kind="person", model="local"))
    session.flush()
    session.add_all([Contact(name="Tom Bright", entity_id=person.id), Entry(content="Tom Bright rang")])
    session.commit()
    for step in ("_backup_if_due", "_install_pending_extras", "_choose_chat_model_if_missing"):
        monkeypatch.setattr(application, step, lambda: None)
    monkeypatch.setattr(passes, "stop_requested", lambda kind: True)
    application._startup_maintenance()
    assert session.query(EntityMention).count() == 0
    monkeypatch.setattr(passes, "stop_requested", lambda kind: False)
    application._startup_maintenance()
    assert session.query(EntityMention).count() == 1


def test_a_sweep_takes_no_ordinary_name(client, session, suite_clock):
    _name(client, _contact(client, "Tom Bright"), "Brighty")
    before = _state(session)
    names_let_go.let_go(session)
    assert _state(session) == before


def test_with_the_vault_locked_a_private_notes_words_are_in_no_list_and_no_export(client, session, suite_clock):
    """While it is unlocked the owner's own list and exports hold them; the key gone, a signed-in session gets none."""
    _signed_in(client)
    _unlock(client)
    tom = _contact(client, "Tom Bright")
    note = _note(client, "Tom Bright rang about the marrow")
    _seal(client, tom)
    _ok(client.post(f"/entries/{note}/privacy", json={"private": True}))
    routes = ("/entries", f"/entries/{note}", "/export/csv", "/export/json", "/contacts", "/library?q=Tom")

    def told():
        return [any(word in client.get(route).text for word in ("Tom Bright", "marrow")) for route in routes]

    assert told() == [True] * len(routes)
    vault.close()
    assert told() == [False] * len(routes)
    assert client.get("/entries").status_code == 200
