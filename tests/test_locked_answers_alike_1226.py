"""While something private is shut, no answer tells a person with a private contact from one with none.

One notebook holds both: "Tom Bright" has a private contact, "Zed Quills" has none, and their notes are alike. Every
request a locked window can make is made of each, and the two answers must read the same once the name is taken out.
The plain write never happens. A notebook with nothing private is asked nothing new."""

from __future__ import annotations

import json
import re
from datetime import timedelta

import pytest

from tests._clock import SUITE_NOW, pin_clock
from tests.test_other_names_1222 import _match_now, _note, _ok  # noqa: F401 - the fixture
from tests.test_private_spaces_round2 import _lock, _signed_in, _space, _unlock
from tessellate.core import spacelock, vault
from tessellate.core.database import Contact, Entity, EntityMention
from tessellate.core.database_models_more import AuditLog

NAMES = ("Tom Bright", "Zed Quills")


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)
    yield
    spacelock.close_all()


def _person(client, session, name, notes=3):
    ids = [_note(client, f"{name} rang about the fence, call {at}") for at in range(notes)]
    person = Entity(name=name, kind="person", model="m")
    session.add(person)
    session.flush()
    session.add_all(EntityMention(entity_id=person.id, entry_id=entry_id) for entry_id in ids)
    session.commit()
    return person.id


def _move(client, contact, space):
    _ok(client.post(f"/spaces/{space}/move", json={"kind": "contact", "ids": [contact["id"]], "from": {}}))


class Book:
    """Tom (private contact) and Zed (none), two plain people to merge with, and an Undo of each made while open."""

    def __init__(self, client, session, how):
        _signed_in(client)
        _unlock(client)
        self.client, self.session = client, session
        self.people = {name: _person(client, session, name) for name in (*NAMES, "Mo Reed", "Ada Fox")}
        self.undo = {
            name: _ok(client.post(f"/entities/{self.people[name]}/names", json={"name": f"Old {name.split()[0]}"}))["undo_id"]
            for name in NAMES
        }
        self.merged = {}
        for name in NAMES:
            twin = _person(client, session, f"{name} Junior", notes=0)
            self.merged[name] = _ok(client.post(f"/entities/{twin}/merge", json={"into_id": self.people[name]}))["undo_id"]
        self.contact = _ok(client.post("/contacts", json={"name": NAMES[0]}), 201)
        if how == "mark":
            _ok(client.post(f"/contacts/{self.contact['id']}/privacy", json={"private": True}))
        else:
            _move(client, self.contact, _space(client))
        #: Sealing takes Tom's other names and their lines with it. Zed is left as bare, so that the two differ only
        #: by the private contact.
        session.expire_all()
        session.get(Entity, self.people[NAMES[1]]).aliases = None
        session.query(AuditLog).filter(AuditLog.entity_id == self.people[NAMES[1]], AuditLog.entity_type == "entity").delete()
        session.commit()
        _lock(client)
        if how != "space":
            vault.close()

    def plain(self, name):
        """What the entity table and the log hold of this person."""
        self.session.expire_all()
        row = self.session.get(Entity, self.people[name])
        return row.name, row.aliases or []


def _alike(book, name, answer):
    """An answer with this person's own name and number taken out."""
    text = json.dumps(answer.json(), sort_keys=True) if answer.content else ""
    for word in (f"Old {name.split()[0]}", name, name.split()[0]):
        text = text.replace(word, "§")
    text = re.sub(r'"(id|entity_id|kept|undo_id|entry_id|correction_id)": \d+', r'"\1": #', text)
    return answer.status_code, text


def _actions(book, name):
    client, pid, mo = book.client, book.people[name], book.people["Mo Reed"]
    nick = f"{name.split()[0]}my"
    yield "add", client.post(f"/entities/{pid}/names", json={"name": nick})
    yield "add anyway", client.post(f"/entities/{pid}/names", json={"name": nick, "anyway": True})
    yield "add their name to another", client.post(f"/entities/{book.people['Ada Fox']}/names", json={"name": name})
    yield "patch", client.patch(f"/entities/{pid}", json={"aliases": [f"Old {name.split()[0]}", nick]})
    yield "patch empty", client.patch(f"/entities/{pid}", json={"aliases": []})
    yield "remove", client.post(f"/entities/{pid}/names/remove", json={"name": f"Old {name.split()[0]}"})
    yield "undo a name", client.post(f"/entities/names/{book.undo[name]}/undo")
    yield "undo a merge", client.post(f"/entities/merges/{book.merged[name]}/undo")
    yield "merge away", client.post(f"/entities/{pid}/merge", json={"into_id": mo})
    yield "merge in", client.post(f"/entities/{mo}/merge", json={"into_id": pid})
    yield "accept a merge", client.post("/suggestions/merges/accept", json={"keep_id": mo, "merge_id": pid})
    yield "page", client.get(f"/entities/{pid}")


@pytest.mark.parametrize("how", ["space", "mark", "space, no key"])
def test_every_answer_reads_the_same_with_and_without_a_private_contact(client, session, how):
    book = Book(client, session, how)
    before = [book.plain(name) for name in NAMES]
    tom, zed = ([(what, _alike(book, name, answer)) for what, answer in _actions(book, name)] for name in NAMES)
    assert tom == zed
    assert book.plain("Tom Bright") == before[0], "nothing was written in the open"
    assert all("private contact" not in text for _, (_, text) in tom)


@pytest.mark.parametrize("how", ["space", "mark", "space, no key"])
def test_the_log_keeps_no_line_that_says_there_was_a_private_contact(client, session, how):
    book = Book(client, session, how)

    feed = _ok(client.get("/events?tail=100&entity_type=entity"))
    assert not [row for row in feed["items"] if row["entity_id"] == book.people["Tom Bright"] or "private" in (row["detail"] or "")]


@pytest.mark.parametrize("how", ["space", "mark", "space, no key"])
def test_a_contact_made_for_their_name_while_shut_is_like_any_other(client, session, how):
    book = Book(client, session, how)

    def made(name):
        page = _ok(client.post("/contacts", json={"name": name}), 201)
        return page["entity_id"] == book.people[name], len(page["named_in"])

    assert made("Tom Bright") == made("Zed Quills")


@pytest.mark.parametrize("how", ["space", "mark", "space, no key"])
def test_an_entity_asked_for_by_a_new_contact_answers_alike(client, session, how):
    book = Book(client, session, how)
    answers = [client.post("/contacts", json={"name": "Someone Else", "entity_id": book.people[name]}).status_code for name in NAMES]
    assert answers[0] == answers[1]


def test_the_locked_row_of_a_private_contact_does_not_say_whose_it_is(client, session):
    book = Book(client, session, "mark")
    row = next(c for c in _ok(client.get("/contacts"))["contacts"] if c["locked"])
    page = _ok(client.get(f"/contacts/{book.contact['id']}"))
    assert row["entity_id"] is None and page["entity_id"] is None and page["named_in"] == [] and page["events"] == []
    assert "Tom" not in json.dumps([row, page])


def test_a_notebook_with_nothing_private_is_asked_nothing_new(client, session):
    _signed_in(client)
    pid, mo = _person(client, session, "Tom Bright"), _person(client, session, "Mo Reed")
    done = _ok(client.post(f"/entities/{pid}/names", json={"name": "Tommo"}))
    _ok(client.patch(f"/entities/{pid}", json={"aliases": ["Tommo", "TB"]}))
    _ok(client.post(f"/entities/{pid}/names/remove", json={"name": "TB"}))
    _ok(client.post(f"/entities/names/{done['undo_id']}/undo"))
    merged = _ok(client.post(f"/entities/{pid}/merge", json={"into_id": mo}))
    _ok(client.post(f"/entities/merges/{merged['undo_id']}/undo"))


def test_a_person_with_an_open_contact_is_changed_while_spaces_are_shut(client, session):
    _signed_in(client)
    _unlock(client)
    open_one = _ok(client.post("/contacts", json={"name": "Nia Cole"}), 201)
    _space(client)
    _lock(client)
    _ok(client.post(f"/entities/{open_one['entity_id']}/names", json={"name": "Ni"}))
    assert session.query(AuditLog).count() and session.query(Contact).count()


# ---- the lists that name people (L-general-9500) ------------------------------------------------------------------


def _remind(client, text):
    due = (SUITE_NOW + timedelta(hours=2)).isoformat()
    return _ok(client.post("/reminders", json={"text": text, "due_at": due}), 201)["id"]


def _listed(client):
    """Who the `@` list, the contact offers and the reminder briefs name, and what the list says it left out."""
    at = _ok(client.get("/contacts/people"))
    briefs = _ok(client.get("/reminders/briefs"))
    return (
        {p["name"] for p in at["people"]},
        {o["name"] for o in _ok(client.get("/contacts/offers"))["offers"]},
        {name for brief in briefs.values() for name in brief["names"]},
        at["unchecked"],
    )


@pytest.mark.parametrize("how", ["space", "mark", "space, no key"])
def test_the_lists_of_people_say_nothing_of_who_has_a_private_contact(client, session, how):
    Book(client, session, how)
    reminders = {name: _remind(client, f"Call {name}") for name in NAMES}
    people, offered, briefed, unchecked = _listed(client)
    assert not (set(NAMES) | {"Mo Reed", "Ada Fox"}) & (people | offered | briefed) and unchecked
    for name in NAMES:
        assert _ok(client.get(f"/reminders/{reminders[name]}/brief")) == {"names": [], "notes": []}


@pytest.mark.parametrize("how", ["space", "mark", "space, no key"])
def test_a_mention_written_while_shut_counts_alike(client, session, how):
    book = Book(client, session, how)

    def counted(name):
        _note(client, f"Lunch with [[@{name}]] on Friday")
        session.expire_all()
        return session.query(EntityMention).filter(EntityMention.entity_id == book.people[name]).count()

    assert counted("Tom Bright") == counted("Zed Quills") == 4, "and the mention is kept, three notes and this one"


def test_shut_spaces_holding_no_private_contact_answer_the_same_way(client, session):
    _signed_in(client)
    _unlock(client)
    _person(client, session, "Zed Quills")
    _ok(client.post("/contacts", json={"name": "Nia Cole"}), 201)
    _note(client, "Nia Cole rang")
    _space(client)
    _lock(client)
    _remind(client, "Call Zed Quills")
    _remind(client, "Call Nia Cole")
    assert _listed(client) == ({"Nia Cole"}, set(), {"Nia Cole"}, True)


def test_the_lists_of_people_are_whole_where_nothing_is_private(client, session):
    _signed_in(client)
    _person(client, session, "Zed Quills")
    _remind(client, "Call Zed Quills")
    assert _listed(client) == ({"Zed Quills"}, {"Zed Quills"}, {"Zed Quills"}, False)
