"""L-general-747: the contact book. A contact is the stored form of a person entity: its details, free fields and a
log of interactions with linked notes. The private notes rules hold: a private or binned note is left out of every
list, a private contact's words are sealed in the database, and a private contact never copies its name into the
unsealed entity table."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime

import pytest

from tessellate.core import deps, spacelock, vault
from tessellate.core.database import Contact, ContactInteraction, ContactNote, Entity, EntityMention, Entry, Reminder
from tests._clock import pin_clock

NOW = datetime(2026, 12, 21, 10, 30)
PHONE = "+44 7700 900123"


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    pin_clock(monkeypatch, NOW)


def _make(client, name="Sam Lee", **extra):
    made = client.post("/contacts", json={"name": name, **extra})
    assert made.status_code == 201, made.text
    return made.json()


def _note(client, text):
    made = client.post("/entries", json={"content": text})
    assert made.status_code in (200, 201), made.text
    return made.json()["id"]


def _db_text() -> str:
    data_dir = deps.get_config().data_dir
    path = data_dir / "memorymap.db"
    if not path.exists():
        path = next(data_dir.glob("*.db"))
    con = sqlite3.connect(path)
    try:
        out = []
        for table in ("contacts", "contact_interactions", "entities"):
            for row in con.execute(f'SELECT * FROM "{table}"'):
                out.extend(str(cell) for cell in row if cell is not None)
        return "\n".join(out)
    finally:
        con.close()


# ---- the record ------------------------------------------------------------------------------------------------


def test_a_contact_keeps_its_details_and_fields_in_order(client):
    made = _make(
        client,
        description="Runs the pottery studio on Mill Lane.",
        details=[
            {"kind": "phone", "label": "mobile", "value": PHONE},
            {"kind": "email", "value": "sam@example.org"},
            {"kind": "address", "value": "4 Mill Lane\nKendal"},
            {"kind": "link", "label": "site", "value": "https://example.org/sam"},
        ],
        fields=[{"label": "Birthday", "value": "3 March"}, {"label": "Met at", "value": "the kiln open day"}],
    )
    assert [d["kind"] for d in made["details"]] == ["phone", "email", "address", "link"]
    assert made["details"][2]["value"] == "4 Mill Lane\nKendal"
    assert made["fields"][0] == {"label": "Birthday", "value": "3 March"}
    again = client.get(f"/contacts/{made['id']}").json()
    assert again["details"] == made["details"] and again["fields"] == made["fields"]
    assert again["created_at"].startswith("2026-12-21")


def test_the_list_is_by_name_and_the_filter_reads_details(client):
    _make(client, "Zoe Park")
    _make(client, "ali Khan", details=[{"kind": "phone", "value": PHONE}])
    rows = client.get("/contacts").json()
    assert [r["name"] for r in rows["contacts"]] == ["ali Khan", "Zoe Park"] and rows["total"] == 2
    assert rows["contacts"][0]["first_detail"]["value"] == PHONE
    resp = client.get("/contacts", params={"q": "7700"})
    assert [r["name"] for r in resp.json()["contacts"]] == ["ali Khan"]


def test_a_patch_changes_only_what_it_sends(client):
    made = _make(client, fields=[{"label": "Company", "value": "Kiln Co"}])
    changed = client.patch(f"/contacts/{made['id']}", json={"description": "Potter"}).json()
    assert changed["description"] == "Potter" and changed["fields"] == [{"label": "Company", "value": "Kiln Co"}]
    renamed = client.patch(f"/contacts/{made['id']}", json={"name": "  Sam   Lee-Hart "}).json()
    assert renamed["name"] == "Sam Lee-Hart"


@pytest.mark.parametrize(
    "body",
    [
        {"name": "   "},
        {"name": "x", "details": [{"kind": "fax", "value": "1"}]},
        {"name": "x", "fields": [{"label": "", "value": "no label"}]},
        {"name": "x", "details": [{"kind": "phone", "value": "1"}] * 31},
    ],
)
def test_a_bad_contact_is_refused(client, body):
    resp = client.post("/contacts", json=body)
    assert resp.status_code in (400, 422)


def test_a_missing_contact_is_a_404(client):
    resp = client.get("/contacts/999")
    assert resp.status_code == 404
    resp = client.patch("/contacts/999", json={"name": "x"})
    assert resp.status_code == 404


# ---- the person entity -----------------------------------------------------------------------------------------


def test_a_new_contact_makes_its_person_and_the_entity_page_opens_it(client, session):
    made = _make(client)
    entity = session.get(Entity, made["entity_id"])
    assert entity.name == "Sam Lee" and entity.kind == "person"
    note = _note(client, "Sam Lee booked the kiln")
    session.add(EntityMention(entity_id=entity.id, entry_id=note))
    session.commit()
    page = client.get(f"/entities/{entity.id}").json()
    assert page["contact"] == made["id"]
    resp = client.get(f"/contacts/{made['id']}")
    assert [n["id"] for n in resp.json()["named_in"]] == [note]


def test_a_contact_finds_the_entity_the_notes_already_name_by_another_name(client, session):
    entity = Entity(name="Samantha Lee", kind="person", aliases=["Sam"])
    session.add(entity)
    session.commit()
    assert _make(client, "sam")["entity_id"] == entity.id
    assert session.query(Entity).count() == 1


def test_an_entity_holds_one_contact(client, session):
    first = _make(client)
    clash = client.post("/contacts", json={"name": "Sam", "entity_id": first["entity_id"]})
    assert clash.status_code == 409


def test_a_merged_entity_still_opens_its_contact(client, session):
    made = _make(client, "Sam")
    note = _note(client, "Sam Lee and the glaze")
    other = Entity(name="Sam Lee", kind="person")
    session.add(other)
    session.flush()
    session.get(Entity, made["entity_id"]).merged_into = other.id
    session.add(EntityMention(entity_id=other.id, entry_id=note))
    session.commit()
    resp = client.get(f"/entities/{other.id}")
    assert resp.json()["contact"] == made["id"]


# ---- the interaction log ---------------------------------------------------------------------------------------


def test_an_interaction_is_logged_with_its_notes_newest_first(client):
    made = _make(client)
    a, b = _note(client, "Kiln firing plan"), _note(client, "Glaze order")
    cid = made["id"]
    client.post(f"/contacts/{cid}/interactions", json={"at": "2026-12-01T09:00:00", "text": "Called about the kiln", "note_ids": [a]})
    page = client.post(f"/contacts/{cid}/interactions", json={"at": "2026-12-10T15:00:00", "text": "Coffee", "note_ids": [b, a]}).json()
    assert [i["text"] for i in page["log"]] == ["Coffee", "Called about the kiln"]
    assert [n["id"] for n in page["log"][0]["notes"]] == [b, a]
    assert page["log"][0]["notes"][0]["title"] == "Glaze order"
    assert page["interactions"] == 2 and page["last_at"].startswith("2026-12-10")


def test_an_interaction_without_a_date_is_now(client):
    made = _make(client)
    page = client.post(f"/contacts/{made['id']}/interactions", json={"text": "Met at the market"}).json()
    assert page["log"][0]["at"] == "2026-12-21T10:30:00+00:00"


def test_an_interaction_is_edited_linked_unlinked_and_removed(client, session):
    made = _make(client)
    cid, note = made["id"], _note(client, "Kiln firing plan")
    iid = client.post(f"/contacts/{cid}/interactions", json={"text": "Called"}).json()["log"][0]["id"]
    page = client.post(f"/contacts/{cid}/interactions/{iid}/notes/{note}").json()
    assert [n["id"] for n in page["log"][0]["notes"]] == [note]
    page = client.patch(f"/contacts/{cid}/interactions/{iid}", json={"text": "Called back"}).json()
    assert page["log"][0]["text"] == "Called back" and page["log"][0]["notes"][0]["id"] == note
    page = client.delete(f"/contacts/{cid}/interactions/{iid}/notes/{note}").json()
    assert page["log"][0]["notes"] == []
    page = client.delete(f"/contacts/{cid}/interactions/{iid}").json()
    assert page["log"] == [] and session.query(ContactNote).count() == 0


def test_an_interaction_from_another_contact_or_a_missing_note_is_a_404(client):
    a, b = _make(client, "Ann"), _make(client, "Bo")
    iid = client.post(f"/contacts/{a['id']}/interactions", json={"text": "Lunch"}).json()["log"][0]["id"]
    resp = client.delete(f"/contacts/{b['id']}/interactions/{iid}")
    assert resp.status_code == 404
    resp = client.post(f"/contacts/{a['id']}/interactions/{iid}/notes/9999")
    assert resp.status_code == 404
    resp = client.post(f"/contacts/{a['id']}/interactions", json={"text": "  "})
    assert resp.status_code in (400, 422)


def test_deleting_a_contact_takes_its_log_but_not_its_person_or_notes(client, session):
    made = _make(client)
    note = _note(client, "Kiln firing plan")
    client.post(f"/contacts/{made['id']}/interactions", json={"text": "Called", "note_ids": [note]})
    resp = client.delete(f"/contacts/{made['id']}")
    assert resp.json() == {"deleted": made["id"]}
    #: A delete bins (L-general-3330); for good is the purge.
    purged = client.delete(f"/contacts/{made['id']}/purge")
    assert purged.status_code == 200
    session.expire_all()
    assert session.query(ContactInteraction).count() == 0 and session.query(ContactNote).count() == 0
    assert session.get(Entity, made["entity_id"]) is not None and session.get(Entry, note) is not None


# ---- private notes rules ---------------------------------------------------------------------------------------


def test_a_private_or_binned_note_is_left_out_of_the_log_and_named_in(client, session):
    made = _make(client)
    shown, hidden, binned = _note(client, "Sam Lee and the kiln"), _note(client, "Sam Lee and a secret"), _note(client, "Sam Lee old")
    for entry_id in (shown, hidden, binned):
        session.add(EntityMention(entity_id=made["entity_id"], entry_id=entry_id))
    session.get(Entry, hidden).is_private = True
    session.get(Entry, binned).is_deleted = True
    session.commit()
    client.post(f"/contacts/{made['id']}/interactions", json={"text": "Talked", "note_ids": [shown, hidden]})
    page = client.get(f"/contacts/{made['id']}").json()
    assert [n["id"] for n in page["log"][0]["notes"]] == [shown]
    assert [n["id"] for n in page["named_in"]] == [shown]


def test_an_event_naming_the_person_shows_unless_its_note_is_private(client, session):
    made = _make(client)
    hidden = _note(client, "Private plans")
    session.get(Entry, hidden).is_private = True
    session.commit()
    session.add(Reminder(text="Studio visit", kind="event", due_at=datetime(2026, 12, 28, 14), people=json.dumps(["sam lee"])))
    session.add(Reminder(text="Secret visit", kind="event", due_at=datetime(2026, 12, 29, 14), people=json.dumps(["Sam Lee"]), entry_id=hidden))
    session.add(Reminder(text="Other", kind="event", due_at=datetime(2026, 12, 30, 14), people=json.dumps(["Zoe"])))
    session.commit()
    resp = client.get(f"/contacts/{made['id']}")
    assert [e["text"] for e in resp.json()["events"]] == ["Studio visit"]


def test_a_private_contact_is_sealed_and_never_names_an_entity(client, session, unlocked_vault):
    made = _make(client, "Morgan Vale", is_private=True, details=[{"kind": "phone", "value": PHONE}])
    assert made["entity_id"] is None and made["is_private"] is True
    client.post(f"/contacts/{made['id']}/interactions", json={"text": "Signed the boathouse lease"})
    text = _db_text()
    assert "Morgan" not in text and "7700" not in text and "boathouse" not in text
    resp = client.get(f"/contacts/{made['id']}")
    assert resp.json()["details"][0]["value"] == PHONE


def test_a_private_contact_while_locked_reads_as_its_placeholder_and_refuses_edits(client, unlocked_vault):
    made = _make(client, "Morgan Vale", is_private=True)
    vault.close()
    page = client.get(f"/contacts/{made['id']}").json()
    assert page["locked"] is True and page["name"] == "A private contact" and page["details"] == [] and page["log"] == []
    resp = client.patch(f"/contacts/{made['id']}", json={"description": "x"})
    assert resp.status_code == 409
    resp = client.post(f"/contacts/{made['id']}/interactions", json={"text": "x"})
    assert resp.status_code == 409
    resp = client.post("/contacts", json={"name": "New", "is_private": True})
    assert resp.status_code == 409


def test_making_a_contact_private_seals_its_log_and_ordinary_unseals_it(client, unlocked_vault):
    made = _make(client, "Morgan Vale")
    client.post(f"/contacts/{made['id']}/interactions", json={"text": "Signed the boathouse lease"})
    assert "boathouse" in _db_text()
    sealed = client.post(f"/contacts/{made['id']}/privacy", json={"private": True}).json()
    assert sealed["is_private"] is True and sealed["log"][0]["text"] == "Signed the boathouse lease"
    assert "boathouse" not in _db_text()
    back = client.post(f"/contacts/{made['id']}/privacy", json={"private": False}).json()
    assert back["is_private"] is False and "boathouse" in _db_text()


def test_privacy_needs_the_key(client):
    made = _make(client)
    resp = client.post(f"/contacts/{made['id']}/privacy", json={"private": True})
    assert resp.status_code == 409


def test_a_contact_in_a_private_space_is_sealed_and_makes_no_entity(client):
    spacelock.close_all()
    token = client.post("/auth/setup", json={"password": "first-pass"}).json()["token"]
    client.headers.update({"X-Auth-Token": token})
    try:
        space = client.post("/spaces", json={"name": "Vault", "is_private": True}).json()["id"]
        resp = client.post("/private-spaces/unlock", json={"secret": "first-pass"})
        assert resp.status_code == 200
        inside = {"X-Workspace-ID": space}
        made = client.post("/contacts", json={"name": "Morgan Vale", "description": "boathouse keys"}, headers=inside)
        assert made.status_code == 201, made.text
        assert made.json()["entity_id"] is None
        text = _db_text()
        assert "Morgan" not in text and "boathouse" not in text
        resp = client.get("/contacts", headers={"X-Workspace-ID": "default"})
        assert resp.json()["contacts"] == []
        resp = client.get("/contacts", headers=inside)
        assert [c["name"] for c in resp.json()["contacts"]] == ["Morgan Vale"]
        cid = made.json()["id"]
        refused = client.post(f"/contacts/{cid}/privacy", json={"private": False}, headers=inside)
        assert refused.status_code == 409
    finally:
        spacelock.close_all()


def test_purging_a_note_drops_its_links(client, session):
    made = _make(client)
    note = _note(client, "Kiln firing plan")
    client.post(f"/contacts/{made['id']}/interactions", json={"text": "Called", "note_ids": [note]})
    from tessellate.entry import manager_purge

    manager_purge._delete_entry_dependents(session, [note])
    session.commit()
    session.expire_all()
    assert session.query(ContactNote).count() == 0
    assert session.query(Contact).count() == 1


def test_a_number_is_found_however_it_is_spaced(client):
    """0499888777 found nobody when the contact held "0499 888 777"; words and short numbers match as they are typed."""
    _make(client, name="Spaced", details=[{"kind": "phone", "value": "(0499) 888-777"}, {"kind": "phone", "value": "12"}])
    _make(client, name="Solid", details=[{"kind": "phone", "value": "+61411222333"}])

    def found(q):
        return [c["name"] for c in client.get("/contacts", params={"q": q}).json()["contacts"]]

    assert found("0499888777") == found("0499 888") == ["Spaced"]
    assert found("+61 411 222 333") == ["Solid"]
    assert found("77712") == [], "two numbers are not read as one"
    assert found("spaced 0499888777") == []
