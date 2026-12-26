"""L-general-6352: links between two contacts, set by hand, on both pages and on the Graph."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest
from sqlalchemy import inspect, text

from tessellate.core import deps, vault
from tests._clock import pin_clock


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    pin_clock(monkeypatch, datetime(2026, 12, 26, 10, 30))


def _contact(client, name, **extra):
    said = client.post("/contacts", json={"name": name, **extra})
    assert said.status_code == 201, said.text
    return said.json()


def _link(client, one, other, kind):
    who = one["id"]
    return client.post(f"/contacts/{who}/relations", json={"other_id": other["id"], "kind": kind})


def _relations(client, contact):
    return [(r["name"], r["label"]) for r in client.get(f"/contacts/{contact['id']}").json()["relations"]]


def test_a_link_reads_the_right_way_round_on_both_pages(client):
    ada, ben = _contact(client, "Ada"), _contact(client, "Ben")
    said = _link(client, ada, ben, "child")
    assert said.status_code == 201, said.text
    assert _relations(client, ada) == [("Ben", "Child")] and _relations(client, ben) == [("Ada", "Parent")]
    page = client.get(f"/contacts/{ada['id']}").json()
    assert {"kind": "partner", "label": "Partner"} in page["relation_kinds"]


def test_one_link_a_pair_and_no_self_or_unknown_kind(client):
    ada, ben = _contact(client, "Ada"), _contact(client, "Ben")
    assert _link(client, ada, ben, "partner").status_code == 201
    again = [_link(client, ada, ben, "friend"), _link(client, ben, ada, "friend"), _link(client, ada, ada, "friend"), _link(client, ada, ben, "nemesis")]
    assert [s.status_code for s in again] == [409, 409, 422, 422]


def test_a_link_is_taken_off_from_either_side(client):
    ada, ben = _contact(client, "Ada"), _contact(client, "Ben")
    made = _link(client, ada, ben, "colleague").json()
    who, relation = ben["id"], made["relation_id"]
    gone = client.delete(f"/contacts/{who}/relations/{relation}")
    assert gone.status_code == 200 and _relations(client, ada) == [] and _relations(client, ben) == []


def test_the_graph_draws_the_link_and_says_what_it_is(client):
    ada, ben = _contact(client, "Ada"), _contact(client, "Ben")
    _link(client, ada, ben, "partner")
    web = client.get("/graph/contacts").json()
    assert [(e["way"], e["why"]) for e in web["edges"]] == [("linked", "Partners")]
    assert [w["label"] for w in web["ways"]] == ["Linked by you"]


def test_a_binned_contact_leaves_the_others_page_and_comes_back(client):
    ada, ben = _contact(client, "Ada"), _contact(client, "Ben")
    _link(client, ada, ben, "sibling")
    binned = client.delete(f"/contacts/{ben['id']}")
    assert binned.status_code < 300 and _relations(client, ada) == []
    back = client.post(f"/bin/contact/{ben['id']}/restore")
    assert back.status_code < 300, back.text
    assert _relations(client, ada) == [("Ben", "Sibling")]


def test_a_private_contact_is_never_named_on_an_ordinary_page(client, unlocked_vault):
    ada, ben = _contact(client, "Ada"), _contact(client, "Ben Secret")
    _link(client, ada, ben, "friend")
    shut = client.post(f"/contacts/{ben['id']}/privacy", json={"private": True})
    assert shut.status_code == 200
    assert _relations(client, ada) == [] and _relations(client, ben) == [("Ada", "Friend")]
    web = client.get("/graph/contacts").json()
    assert web["edges"] == []
    vault.close()
    assert _relations(client, ben) == []


def test_a_join_carries_links_over_and_its_undo_puts_them_back(client):
    ada, twin, ben = _contact(client, "Ada"), _contact(client, "Ada"), _contact(client, "Ben")
    _link(client, twin, ben, "manager")
    joined = client.post(f"/contacts/{ada['id']}/join", json={"other_id": twin["id"]})
    assert joined.status_code == 200, joined.text
    assert _relations(client, ada) == [("Ben", "Manager")] and _relations(client, ben) == [("Ada", "Report")]
    parted = client.post(f"/contacts/{ada['id']}/part", json=joined.json()["joined"])
    assert parted.status_code == 200, parted.text
    assert _relations(client, ada) == [] and _relations(client, twin) == [("Ben", "Manager")]


def test_undoing_a_join_puts_back_a_link_to_a_contact_in_the_bin(client):
    ada, twin, ben = _contact(client, "Ada"), _contact(client, "Ada"), _contact(client, "Ben")
    _link(client, twin, ben, "manager")
    client.delete(f"/contacts/{ben['id']}")
    joined = client.post(f"/contacts/{ada['id']}/join", json={"other_id": twin["id"]}).json()["joined"]
    parted = client.post(f"/contacts/{ada['id']}/part", json=joined)
    back = client.post(f"/bin/contact/{ben['id']}/restore")
    assert parted.status_code == 200 and back.status_code == 200
    assert _relations(client, ada) == [] and _relations(client, twin) == [("Ben", "Manager")]


def test_the_contacts_file_names_who_they_are_linked_to(client):
    ada, ben = _contact(client, "Ada"), _contact(client, "Ben")
    _link(client, ada, ben, "partner")
    cards = client.get("/contacts/export.vcf").text
    assert "RELATED;TYPE=partner;VALUE=text:Ben\r\n" in cards and "RELATED;TYPE=partner;VALUE=text:Ada\r\n" in cards


def test_an_old_database_gets_the_table(client, app_state):
    engine = deps.get_db().engine
    with engine.begin() as connection:
        connection.execute(text("DROP TABLE contact_relations"))
    type(deps.get_db())(Path(engine.url.database))
    assert "contact_relations" in inspect(engine).get_table_names()


def test_undoing_a_join_never_takes_a_link_made_since(client):
    """The join drops the pair's own link, whose row was the newest: the next link must not take its number, and
    the Undo must not write over it."""
    ada, twin = _contact(client, "Ada"), _contact(client, "Ada")
    dropped = _link(client, ada, twin, "sibling").json()["relation_id"]
    joined = client.post(f"/contacts/{ada['id']}/join", json={"other_id": twin["id"]}).json()["joined"]
    cy, di = _contact(client, "Cy"), _contact(client, "Di")
    since = _link(client, cy, di, "friend").json()["relation_id"]
    assert since != dropped
    parted = client.post(f"/contacts/{ada['id']}/part", json=joined)
    assert parted.status_code == 200
    assert _relations(client, cy) == [("Di", "Friend")] and _relations(client, ada) == [("Ada", "Sibling")]


def test_put_back_leaves_a_row_it_did_not_remove(client):
    """A join's Undo comes from the client: a row number that is somebody else's link now is left alone."""
    ada, twin = _contact(client, "Ada"), _contact(client, "Ada")
    _link(client, ada, twin, "sibling")
    joined = client.post(f"/contacts/{ada['id']}/join", json={"other_id": twin["id"]}).json()["joined"]
    cy, di = _contact(client, "Cy"), _contact(client, "Di")
    since = _link(client, cy, di, "friend").json()["relation_id"]
    joined["relations"][0][0] = since
    parted = client.post(f"/contacts/{ada['id']}/part", json=joined)
    assert parted.status_code == 200
    assert _relations(client, cy) == [("Di", "Friend")]


def test_an_old_database_stops_reusing_link_numbers(client, app_state):
    engine = deps.get_db().engine
    with engine.begin() as connection:
        connection.execute(text("DROP TABLE contact_relations"))
        connection.execute(text("CREATE TABLE contact_relations (id INTEGER NOT NULL PRIMARY KEY, contact_id INTEGER NOT NULL, other_id INTEGER NOT NULL, kind VARCHAR(12) NOT NULL, created_at DATETIME NOT NULL)"))
    type(deps.get_db())(Path(engine.url.database))
    with engine.connect() as connection:
        assert "AUTOINCREMENT" in connection.execute(text("SELECT sql FROM sqlite_master WHERE name = 'contact_relations'")).scalar()


def _import(client, cards: str, step: str = "import"):
    return client.post(f"/contacts/vcf/{step}", files={"file": ("c.vcf", cards.encode(), "text/vcard")}).json()


def test_a_contacts_file_brings_its_links_back(client):
    ada, ben = _contact(client, "Ada"), _contact(client, "Ben")
    _link(client, ada, ben, "manager")
    cards = client.get("/contacts/export.vcf").text
    for who in (ada, ben):
        client.delete(f"/contacts/{who['id']}?unmade=true")
    assert [row["links"] for row in _import(client, cards, "preview")["rows"]] == [1, 0]  # one link, said once
    done = _import(client, cards)
    by_name = {c["name"]: c for c in client.get("/contacts").json()["contacts"]}
    assert _relations(client, by_name["Ada"]) == [("Ben", "Manager")] and _relations(client, by_name["Ben"]) == [("Ada", "Report")]
    assert [x["contact"] for x in done["linked"]] == [by_name["Ada"]["id"]]
    again = _import(client, cards)
    assert again["linked"] == again["added"] == again["changed"] == []


def test_a_contacts_file_links_two_already_here_and_leaves_their_own_link(client):
    ada, ben = _contact(client, "Ada"), _contact(client, "Ben")
    card = "BEGIN:VCARD\r\nVERSION:4.0\r\nFN:Ada\r\nRELATED;TYPE=partner;VALUE=text:Ben\r\nRELATED;TYPE=spouse:urn:uuid:1\r\nRELATED;TYPE=friend;VALUE=text:Nobody\r\nEND:VCARD\r\n"
    (row,) = _import(client, card, "preview")["rows"]
    assert row["status"] == "more" and row["links"] == 1 and row["adds"] == []
    done = _import(client, card)
    assert done["changed"] == [] and len(done["linked"]) == 1 and _relations(client, ada) == [("Ben", "Partner")]
    undone = client.delete(f"/contacts/{done['linked'][0]['contact']}/relations/{done['linked'][0]['relation']}")
    assert undone.status_code == 200
    _link(client, ada, ben, "friend")
    assert _import(client, card)["linked"] == [] and _relations(client, ada) == [("Ben", "Friend")]
