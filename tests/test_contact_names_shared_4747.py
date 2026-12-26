"""Two contacts and one name (L-general-4747's join, and two made by hand): a private one's name is left nowhere in the
open, and the one still shown takes the notes the name is owed."""

from __future__ import annotations

import sqlite3

from tessellate.core import deps
from tests.test_contacts_api_747 import _make


def _note(client, words: str) -> int:
    return client.post("/entries", json={"content": words}).json()["id"]


def _in_the_open(word: str) -> list[str]:
    """Where `word` still reads, of the activity log and the people of the notes."""
    con = sqlite3.connect(deps.get_db().engine.url.database)
    try:
        return [f"{table}: {row}" for table in ("audit_log", "entities", "contacts")
                for row in con.execute(f'SELECT * FROM "{table}"') if word.casefold() in str(row).casefold()]
    finally:
        con.close()


def _page(client, contact):
    return client.get(f"/contacts/{contact['id']}").json()


def _private(client, contact, private: bool = True) -> None:
    done = client.post(f"/contacts/{contact['id']}/privacy", json={"private": private})
    assert done.status_code == 200, done.text


def test_a_join_undone_leaves_nothing_that_says_a_name_made_private_later(client, unlocked_vault):
    keep, other = _make(client, "Ann Lee"), _make(client, "Morgana Vale")
    one = client.post(f"/contacts/{keep['id']}/join", json={"other_id": other["id"]}).json()
    done = client.post(f"/contacts/{keep['id']}/part", json=one["joined"])
    assert done.status_code == 200
    _private(client, {"id": one["joined"]["id"]})
    assert _in_the_open("Morgana") == []


def _two_sams(client):
    first, second = _make(client, "Sam Lee"), _make(client, "Sam Lee")
    note = _note(client, "Rang [[@Sam Lee]] about the boiler")
    assert [n["id"] for n in _page(client, first)["named_in"]] == [note]
    assert _page(client, first)["entity_id"] and _page(client, second)["entity_id"] is None
    return first, second, note


def _has_the_notes(client, contact, note) -> None:
    page = _page(client, contact)
    assert page["entity_id"] is not None
    assert [n["id"] for n in page["named_in"]] == [note]


def test_the_other_of_a_name_takes_its_notes_when_the_first_is_made_private(client, unlocked_vault):
    first, second, note = _two_sams(client)
    _private(client, first)
    _has_the_notes(client, second, note)
    assert _page(client, first)["entity_id"] is None
    _private(client, first, False)
    _has_the_notes(client, first, note)  # the oldest of the name again
    assert _page(client, second)["entity_id"] is None


def test_the_other_of_a_name_takes_its_notes_while_the_first_is_in_the_bin(client):
    first, second, note = _two_sams(client)
    done = client.delete(f"/contacts/{first['id']}")
    assert done.status_code == 200
    _has_the_notes(client, second, note)
    done = client.post(f"/bin/contact/{first['id']}/restore")
    assert done.status_code == 200
    _has_the_notes(client, first, note)
    assert _page(client, second)["entity_id"] is None


def test_the_other_of_a_name_keeps_its_notes_when_the_first_is_purged(client):
    first, second, note = _two_sams(client)
    client.delete(f"/contacts/{first['id']}")
    done = client.delete(f"/contacts/{first['id']}/purge")
    assert done.status_code == 200
    _has_the_notes(client, second, note)


def test_a_name_no_note_holds_passes_to_the_other_too(client, unlocked_vault):
    """The first's person was only its own name, so sealing takes it: the other gets one of its own."""
    first, second = _make(client, "Sam Lee"), _make(client, "Sam Lee")
    _private(client, first)
    assert _page(client, second)["entity_id"] is not None
    note = _note(client, "Rang @Sam Lee")
    assert [n["id"] for n in _page(client, second)["named_in"]] == [note]


def test_a_plain_mention_two_contacts_shared_reaches_the_one_left(client):
    first, second = _make(client, "Sam Lee"), _make(client, "Sam Lee")
    note = _note(client, "Rang @Sam Lee")  # two people: nobody's
    assert client.get(f"/contacts/{second['id']}").status_code == 200
    gone = client.delete(f"/contacts/{first['id']}")
    assert gone.status_code == 200
    _has_the_notes(client, second, note)


def test_a_contact_made_while_the_first_is_in_the_bin_keeps_the_name(client):
    first = _make(client, "Sam Lee")
    gone = client.delete(f"/contacts/{first['id']}")
    assert gone.status_code == 200
    later = _make(client, "Sam Lee")
    person = _page(client, later)["entity_id"]
    back = client.post(f"/bin/contact/{first['id']}/restore")
    assert back.status_code == 200
    assert _page(client, later)["entity_id"] == person and _page(client, first)["entity_id"] is None
