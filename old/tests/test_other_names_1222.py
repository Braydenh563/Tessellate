"""w-nicknames-1222 (the owner: "also do contacts and people recognise nicknames? can they be set?"): a person's other
names are set by hand, matched in notes already written and in the ones written next, taken back whole, and sealed
exactly as a private contact's name is."""

from __future__ import annotations

import sqlite3

import pytest

from tessellate.core import deps, jobs, vault
from tessellate.core.database import AuditLog, Contact, Entity, EntityMention


@pytest.fixture(autouse=True)
def _match_now(monkeypatch):
    """The background match runs where it is queued, so a test reads what it left."""
    real = jobs.enqueue

    def enqueue(kind, func, *args, **kwargs):
        if kind != "names":
            return real(kind, func, *args, **kwargs)
        func(*args)
        return 0

    monkeypatch.setattr(jobs, "enqueue", enqueue)


def _ok(answer, status=200):
    assert answer.status_code == status, answer.text
    return answer.json()


def _note(client, text):
    return _ok(client.post("/entries", json={"content": text}), 201)["id"]


def _contact(client, name="Genevieve", **extra):
    return _ok(client.post("/contacts", json={"name": name, **extra}), 201)


def _call(client, contact, name, **extra):
    return client.post(f"/contacts/{contact['id']}/names", json={"name": name, **extra})


def _notes_of(session, entity_id):
    session.expire_all()
    return {row[0] for row in session.query(EntityMention.entry_id).filter(EntityMention.entity_id == entity_id)}


def _entity(session, name):
    entity = Entity(name=name, kind="person")
    session.add(entity)
    session.commit()
    return entity.id


def _database_text() -> str:
    """Every cell of every table, as the file holds it."""
    data_dir = deps.get_config().data_dir
    con = sqlite3.connect(next(data_dir.glob("*.db")))
    con.text_factory = lambda raw: raw.decode("utf-8", "replace")
    out = []
    try:
        for (table,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
            try:
                out += [str(cell) for row in con.execute(f'SELECT * FROM "{table}"') for cell in row if cell is not None]
            except sqlite3.DatabaseError:
                continue  # a search table whose extension this plain connection has not loaded
    finally:
        con.close()
    return "\n".join(out)


# ---- set and seen ----------------------------------------------------------------------------------------------


def test_a_name_added_to_a_contact_is_kept_on_its_person_and_listed(client, session):
    contact = _contact(client)
    page = _ok(_call(client, contact, " Gen "))
    assert page["also_called"] == ["Gen"] and page["undo_id"]
    assert _ok(client.get("/contacts"))["contacts"][0]["also_called"] == ["Gen"]
    assert session.get(Entity, contact["entity_id"]).aliases == ["Gen"]
    assert _ok(_call(client, contact, "gen"))["also_called"] == ["Gen"]
    assert _ok(client.get("/contacts?q=gen"))["contacts"], "the list's own filter finds them by it"


def test_notes_already_written_are_matched_and_the_next_ones_too(client, session):
    old = _note(client, "Gen came over for dinner.")
    other = _note(client, "Gen Z slang is hard to follow.")
    contact = _contact(client)
    page = _ok(_call(client, contact, "Gen"))
    new = _note(client, "Lunch with Gen on the pier.")
    found = _notes_of(session, page["entity_id"])
    assert old in found and new in found and other not in found
    assert {n["id"] for n in _ok(client.get(f"/contacts/{contact['id']}"))["named_in"]} == {old, new}
    assert {m["id"] for m in _ok(client.get(f"/entities/{page['entity_id']}"))["mentions"]} == {old, new}


def test_a_note_rewritten_without_the_name_lets_go_of_it(client, session):
    contact = _contact(client)
    entity_id = _ok(_call(client, contact, "Gen"))["entity_id"]
    note = _note(client, "Gen came over.")
    assert _notes_of(session, entity_id) == {note}
    _ok(client.put(f"/entries/{note}", json={"content": "Nobody came over."}))
    assert _notes_of(session, entity_id) == set()


def test_removing_takes_back_what_only_it_had_matched_and_undo_puts_it_back(client, session):
    only, both = _note(client, "Gen came over."), _note(client, "Genevieve, Gen to us, rang.")
    contact = _contact(client)
    entity_id = _ok(_call(client, contact, "Gen"))["entity_id"]
    assert _notes_of(session, entity_id) == {only, both}
    who = contact["id"]
    gone = _ok(client.post(f"/contacts/{who}/names/remove", json={"name": "Gen"}))
    assert gone["also_called"] == [] and _notes_of(session, entity_id) == {both}
    back = _ok(client.post(f"/entities/names/{gone['undo_id']}/undo"))
    assert back["also_called"] == ["Gen"] and _notes_of(session, entity_id) == {only, both}
    again = _ok(client.post(f"/entities/names/{gone['undo_id']}/undo"))
    assert again["also_called"] == [] and _notes_of(session, entity_id) == {both}


def test_undo_of_an_add_takes_the_name_and_its_matches(client, session):
    note = _note(client, "Gen came over.")
    done = _ok(_call(client, _contact(client), "Gen"))
    assert _notes_of(session, done["entity_id"]) == {note}
    _ok(client.post(f"/entities/names/{done['undo_id']}/undo"))
    assert _notes_of(session, done["entity_id"]) == set()
    answer = client.post("/entities/names/99999/undo")
    assert answer.status_code == 404


def test_the_match_runs_in_chunks_and_twice_adds_nothing(client, session):
    from tessellate.entry import name_matching

    notes = {_note(client, f"Gen came over, visit {n}.") for n in range(7)}
    entity_id = _ok(_call(client, _contact(client), "Gen"))["entity_id"]
    session.query(EntityMention).delete()
    session.commit()
    assert name_matching.match_notes(entity_id, chunk=2) == 7 and _notes_of(session, entity_id) == notes
    assert name_matching.match_notes(entity_id, chunk=2) == 0


@pytest.mark.parametrize("name", ["", "  ", "G", "12"])
def test_a_name_is_at_least_two_letters(client, name):
    assert _call(client, _contact(client), name).status_code == 422


def test_their_own_name_is_not_another_name(client):
    assert _call(client, _contact(client), "genevieve").status_code == 422


# ---- a name that is somebody's already -------------------------------------------------------------------------


def test_a_name_that_is_somebody_elses_says_so_and_asks(client, session):
    _contact(client, "Gen")
    contact = _contact(client, "Genevieve")
    refused = _call(client, contact, "Gen")
    assert refused.status_code == 409
    detail = refused.json()["detail"]
    assert detail["taken_by"]["name"] == "Gen" and detail["same"] is False and "Genevieve" in detail["message"]
    assert _ok(client.get(f"/contacts/{contact['id']}"))["also_called"] == []
    assert _ok(_call(client, contact, "Gen", anyway=True))["also_called"] == ["Gen"]
    assert {c["name"] for c in _ok(client.get("/contacts"))["contacts"]} == {"Gen", "Genevieve"}


def test_a_bare_name_from_the_notes_is_folded_in_and_undo_splits_it(client, session):
    note = _note(client, "gen, sort of, was mentioned.")
    bare = _entity(session, "Gen")
    session.add(EntityMention(entity_id=bare, entry_id=note))
    session.commit()
    contact = _contact(client, "Genevieve")
    refused = _call(client, contact, "Gen")
    assert refused.status_code == 409 and refused.json()["detail"]["same"] is True
    done = _ok(_call(client, contact, "Gen", anyway=True))
    session.expire_all()
    assert session.get(Entity, bare).merged_into == done["entity_id"]
    _ok(client.post(f"/entities/names/{done['undo_id']}/undo"))
    session.expire_all()
    assert session.get(Entity, bare).merged_into is None


def test_the_person_page_takes_a_name_and_removes_it(client, session):
    note = _note(client, "Genevieve rang.")
    entity_id = _entity(session, "Genevieve")
    session.add(EntityMention(entity_id=entity_id, entry_id=note))
    session.commit()
    done = _ok(client.post(f"/entities/{entity_id}/names", json={"name": "Gen"}))
    assert done["also_called"] == ["Gen"]
    page = _ok(client.get(f"/entities/{entity_id}"))
    assert page["also_called"] == ["Gen"] and page["aliases"] == ["Gen"]
    assert next(r for r in _ok(client.get("/entities")) if r["id"] == entity_id)["aliases"] == ["Gen"]
    done = _ok(client.post(f"/entities/{entity_id}/names/remove", json={"name": "Gen"}))
    assert done["also_called"] == []
    answer = client.post(f"/entities/{entity_id}/names/remove", json={"name": "Gen"})
    assert answer.status_code == 404


# ---- a private contact ------------------------------------------------------------------------------------------

NICK = "Zephyrine"
#: Enough of it to find it by, and not the whole, which an answer may echo.
GUESS = "zephyr"


def _nowhere(client, session, contact_id, entity_id=None):
    """The name reaches nothing while locked: no list, page, search, answer to a filter, nor the file itself."""
    vault.close()
    session.expire_all()
    paths = ["/contacts", f"/contacts/{contact_id}", "/entities", f"/search?q={GUESS}", f"/contacts?q={GUESS}"]
    if entity_id:
        paths.append(f"/entities/{entity_id}")
    for path in paths:
        answer = client.get(path)
        assert answer.status_code in (200, 404) and NICK.casefold() not in answer.text.casefold(), path
    assert _ok(client.get(f"/contacts?q={GUESS}"))["contacts"] == []
    assert NICK.casefold() not in _database_text().casefold()


def test_a_private_contacts_other_names_stay_sealed(client, session, unlocked_vault):
    contact = _contact(client, "Genevieve", is_private=True)
    page = _ok(_call(client, contact, NICK))
    assert page["also_called"] == [NICK] and page["undo_id"] is None
    assert page["details"] == [], "it is not listed as a phone or an address"
    done = _ok(client.patch(f"/contacts/{contact['id']}", json={"details": [{"kind": "phone", "value": "1"}]}))
    assert done["also_called"] == [NICK]
    _nowhere(client, session, contact["id"])
    assert _call(client, contact, "Gen").status_code == 409, "locked, nothing is added"
    answer = client.post(f"/contacts/{contact['id']}/names/remove", json={"name": NICK})
    assert answer.status_code == 409


def test_making_a_contact_private_takes_its_other_names_out_of_the_open(client, session, unlocked_vault):
    contact = _contact(client, "Genevieve")
    note = _note(client, "Genevieve rang.")
    entity_id = _ok(_call(client, contact, NICK))["entity_id"]
    key = vault.key()
    assert _notes_of(session, entity_id) == {note}
    sealed = _ok(client.post(f"/contacts/{contact['id']}/privacy", json={"private": True}))
    assert sealed["also_called"] == [NICK]
    _nowhere(client, session, contact["id"], entity_id)
    vault.set_key(key)
    back = _ok(client.post(f"/contacts/{contact['id']}/privacy", json={"private": False}))
    assert back["also_called"] == [NICK] and back["details"] == []
    later = _note(client, f"{NICK} came over.")
    assert later in _notes_of(session, back["entity_id"])


def test_a_note_only_the_name_matched_is_let_go_when_the_contact_is_sealed(client, session, unlocked_vault):
    note = _note(client, f"{NICK} came over.")
    contact = _contact(client, "Genevieve")
    entity_id = _ok(_call(client, contact, NICK))["entity_id"]
    assert _notes_of(session, entity_id) == {note}
    _ok(client.post(f"/contacts/{contact['id']}/privacy", json={"private": True}))
    assert session.query(EntityMention).count() == 0
    row = session.query(Contact).one()
    assert row.entity_id is None and session.get(Entity, entity_id) is None, "made only for the contact"
    assert not any(NICK in str((r.detail, r.payload)) for r in session.query(AuditLog).filter(AuditLog.entity_type != "entry"))


def test_a_name_given_on_the_person_page_of_a_private_contact_is_sealed(client, session, unlocked_vault):
    note = _note(client, "Genevieve rang.")
    entity_id = _entity(session, "Genevieve")
    session.add(EntityMention(entity_id=entity_id, entry_id=note))
    session.commit()
    contact = _contact(client, "Genevieve", is_private=True)
    assert contact["entity_id"] == entity_id
    done = _ok(client.post(f"/entities/{entity_id}/names", json={"name": NICK}))
    assert done["also_called"] == [NICK]
    assert _ok(client.get(f"/entities/{entity_id}"))["also_called"] == [NICK]
    _ok(client.patch(f"/entities/{entity_id}", json={"aliases": [f"{NICK} Two"]}))
    _nowhere(client, session, contact["id"], entity_id)


def test_a_person_with_a_private_contact_is_not_merged_in_the_open(client, session, unlocked_vault):
    contact = _contact(client, "Genevieve")
    other = _entity(session, NICK)
    _ok(client.post(f"/contacts/{contact['id']}/names", json={"name": "Gen"}))
    note = _note(client, "Genevieve rang.")
    assert note
    _ok(client.post(f"/contacts/{contact['id']}/privacy", json={"private": True}))
    entity_id = _ok(client.get(f"/contacts/{contact['id']}"))["entity_id"]
    assert entity_id, "a note names her, so her person stays"
    answer = client.post(f"/entities/{other}/merge", json={"into_id": entity_id})
    assert answer.status_code == 409


def test_a_locked_contact_does_not_answer_whether_a_name_is_taken(client, session, unlocked_vault):
    _ok(_call(client, _contact(client, "Genevieve", is_private=True), NICK))
    other = _contact(client, "Zed")
    assert _call(client, other, NICK).status_code == 409, "open, it says whose it is"
    vault.close()
    assert _ok(_call(client, other, NICK))["also_called"] == [NICK]


# ---- a private space holding an ordinary contact -------------------------------------------------------------------


@pytest.fixture()
def signed_in(client):
    """A password, a token and the private spaces open: a space is sealed or opened by nobody else."""
    from tessellate.core import spacelock

    spacelock.close_all()
    client.headers.update({"X-Auth-Token": _ok(client.post("/auth/setup", json={"password": "first-pass"}))["token"]})
    yield lambda: _ok(client.post("/private-spaces/unlock", json={"secret": "first-pass"}))
    spacelock.close_all()
    vault.close()


def _named_in_a_space(client):
    space = _ok(client.post("/spaces", json={"name": "Allotment"}))["id"]
    here = {"headers": {"X-Workspace-ID": space}}
    contact = client.post("/contacts", json={"name": "Genevieve"}, **here).json()
    done = _ok(client.post(f"/contacts/{contact['id']}/names", json={"name": NICK}, **here))
    assert done["entity_id"], done
    return space, here, contact["id"]


def test_a_space_made_private_seals_its_contacts_other_names_and_gives_them_back(client, session, signed_in):
    space, here, contact = _named_in_a_space(client)
    _ok(client.put(f"/spaces/{space}/private", json={"private": True}))
    assert _ok(client.get(f"/contacts/{contact}", **here))["also_called"] == [NICK]
    _nowhere(client, session, contact)
    locked = client.get(f"/contacts/{contact}", **here)
    assert NICK.casefold() not in locked.text.casefold()
    signed_in()
    _ok(client.put(f"/spaces/{space}/private", json={"private": False, "keep_private": False}))
    session.expire_all()
    page = _ok(client.get(f"/contacts/{contact}", **here))
    assert page["also_called"] == [NICK] and page["details"] == []
    assert session.get(Entity, page["entity_id"]).aliases == [NICK], "back where the notes are matched"


@pytest.mark.parametrize("how", ["keep it private", "delete the space"])
def test_a_contact_whose_private_space_goes_stays_private_of_its_own(client, session, signed_in, how):
    """Sealed on disk but marked ordinary, its next edit and its next name were written in the clear."""
    space, here, contact = _named_in_a_space(client)
    _ok(client.put(f"/spaces/{space}/private", json={"private": True}))
    restore = None
    if how == "keep it private":
        _ok(client.put(f"/spaces/{space}/private", json={"private": False}))
    else:
        restore = _ok(client.delete(f"/spaces/{space}?move_to=default"))["restore"]
        here = {}
    page = _ok(client.get(f"/contacts/{contact}", **here))
    assert page["is_private"] and page["also_called"] == [NICK] and page["details"] == []
    _ok(client.patch(f"/contacts/{contact}", json={"description": "quayside"}, **here))
    _ok(client.post(f"/contacts/{contact}/names", json={"name": "Gigi"}, **here))
    session.expire_all()
    text = _database_text()
    assert not [word for word in ("Genevieve", NICK, "Gigi", "quayside") if word in text]
    if restore:
        _ok(client.post("/spaces/restore", json=restore))
        session.expire_all()
        back = _ok(client.get(f"/contacts/{contact}", headers={"X-Workspace-ID": space}))
        assert not back["is_private"] and back["also_called"] == [NICK, "Gigi"], "its space seals it again"
        assert "Gigi" not in _database_text()
