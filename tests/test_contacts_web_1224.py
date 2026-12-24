"""The contacts web (the owner: "what if I could see a web and how each contact is connected in different ways using
the graph?"): people as nodes, a line for each way two are linked, said in words. The rules are the contact page's
own (`contact_between`), so "In common" and the web cannot disagree; a trait many share is a small hub, not a
hairball; a private contact or note is never counted or named."""

from __future__ import annotations

import json
from datetime import datetime

import pytest

from tessellate.core import spacelock, vault
from tessellate.core.database import Contact, EntityMention, Entry, Reminder
from tests._app_js import frontend_text
from tests._clock import pin_clock

NOW = datetime(2026, 12, 24, 10, 30)


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    pin_clock(monkeypatch, NOW)


def _make(client, name, company=None, fields=(), emails=(), headers=None, **extra):
    fields = [*fields, *([("Company", company)] if company else [])]
    body = {"name": name, "fields": [{"label": k, "value": v} for k, v in fields], "details": [{"kind": "email", "value": e} for e in emails], **extra}
    made = client.post("/contacts", json=body, headers=headers or {})
    assert made.status_code == 201, made.text
    return made.json()


def _note(client, text):
    made = client.post("/entries", json={"content": text})
    assert made.status_code in (200, 201), made.text
    return made.json()["id"]


def _web(client, group="", headers=None):
    got = client.get("/graph/contacts", params={"group": group} if group else {}, headers=headers or {})
    assert got.status_code == 200, got.text
    return got.json()


def _nid(contact):
    return f"contact:{contact['id']}"


def _lines(web, way=None):
    """`{(source, target): why}` for the lines of one way (all of them when none is asked)."""
    return {(e["source"], e["target"]): e["why"] for e in web["edges"] if way is None or e["way"] == way}


def test_no_contacts_is_an_empty_web(client):
    web = _web(client)
    assert web["nodes"] == [] and web["edges"] == [] and web["ways"] == [] and web["total"] == 0


def test_one_contact_is_one_person_and_no_lines(client):
    made = _make(client, "Tilda Moss", company="Harbour")
    web = _web(client)
    assert [n["id"] for n in web["nodes"]] == [_nid(made)] and web["edges"] == []
    node = web["nodes"][0]
    assert node["type"] == "contact" and node["preview"] == "Tilda Moss" and node["contact_id"] == made["id"] and node["category"] == "People"


def test_each_way_is_its_own_line_said_in_words(client):
    a = _make(client, "Tilda Moss", company="Harbour", emails=["tilda@harbour.example"], fields=[("Tags", "climbing, chess")])
    b = _make(client, "Rowan Vale", fields=[("Employer", "harbour"), ("Group", "Chess")], emails=["rowan@harbour.example"])
    web = _web(client)
    pair = (_nid(a), _nid(b))
    assert _lines(web, "company") == {pair: "Both work at Harbour"}
    assert _lines(web, "email") == {pair: "Both have email at harbour.example"}
    assert _lines(web, "tag") == {pair: "Both tagged Chess"}
    assert [(w["way"], w["label"], w["people"]) for w in web["ways"]] == [
        ("company", "Same company", 2),
        ("tag", "Same tag or group", 2),
        ("email", "Same email domain", 2),
    ]


def test_a_public_mail_host_and_a_persons_own_fields_link_nobody(client):
    _make(client, "Tilda Moss", emails=["tilda@gmail.com"], fields=[("Pronouns", "they"), ("Birthday", "1 May")])
    _make(client, "Rowan Vale", emails=["rowan@gmail.com"], fields=[("Pronouns", "they"), ("Birthday", "1 May")])
    assert _web(client)["edges"] == []


def test_the_contact_page_reads_the_same_rules(client):
    a = _make(client, "Tilda Moss", company="Harbour")
    b = _make(client, "Rowan Vale", fields=[("Employer", "Harbour")])
    shared = client.get(f"/contacts/{a['id']}").json()["in_common"]
    assert [(r["label"], r["value"], [c["id"] for c in r["contacts"]]) for r in shared] == [("Company", "Harbour", [b["id"]])]


def test_named_in_the_same_note_counts_the_notes(client, session):
    a, b = _make(client, "Tilda Moss"), _make(client, "Rowan Vale")
    notes = [_note(client, "Lunch by the pier"), _note(client, "Kiln plan"), _note(client, "A secret meeting")]
    for note in notes:
        for contact in (a, b):
            session.add(EntityMention(entity_id=contact["entity_id"], entry_id=note))
    session.get(Entry, notes[2]).is_private = True
    session.commit()
    web = _web(client)
    assert _lines(web, "note") == {(_nid(a), _nid(b)): "Named together in 2 notes"}
    assert "secret" not in json.dumps(web).lower()


def test_a_note_naming_a_crowd_says_nothing_about_a_pair(client, session):
    made = [_make(client, f"Person {i:02d}") for i in range(13)]
    note = _note(client, "Everyone who came")
    for contact in made:
        session.add(EntityMention(entity_id=contact["entity_id"], entry_id=note))
    session.commit()
    assert _web(client)["edges"] == []


def test_the_same_event_links_them_unless_its_note_is_private(client, session):
    a, b = _make(client, "Tilda Moss"), _make(client, "Rowan Vale")
    hidden = _note(client, "private plan")
    session.get(Entry, hidden).is_private = True
    session.add(Reminder(text="Studio visit", kind="event", due_at=datetime(2026, 12, 28, 14), people=json.dumps(["tilda moss", "Rowan Vale"])))
    session.add(Reminder(text="Secret visit", kind="event", due_at=datetime(2026, 12, 29, 14), people=json.dumps(["Tilda Moss", "Rowan Vale"]), entry_id=hidden))
    session.commit()
    web = _web(client)
    assert _lines(web, "event") == {(_nid(a), _nid(b)): "Both in “Studio visit”"}
    assert "Secret" not in json.dumps(web)


def test_the_same_promise_links_them(client):
    a, b = _make(client, "Petra"), _make(client, "Lukas")
    _note(client, "I promised Petra and Lukas I would send the lease.")
    web = _web(client)
    assert _lines(web, "promise") == {(_nid(a), _nid(b)): "In the same promise"}


def test_eight_sharing_are_lines_and_nine_are_a_hub(client):
    eight = [_make(client, f"Person {i:02d}", company="Harbour") for i in range(8)]
    web = _web(client)
    assert len(web["edges"]) == 28 and not [n for n in web["nodes"] if n["type"] == "trait"]
    ninth = _make(client, "Person 08", company="Harbour")
    web = _web(client)
    (hub,) = [n for n in web["nodes"] if n["type"] == "trait"]
    assert hub["preview"] == "Harbour" and hub["way"] == "company" and hub["about"] == "9 people work at Harbour"
    assert len(web["edges"]) == 9 and {e["target"] for e in web["edges"]} == {hub["id"]}
    assert {e["source"] for e in web["edges"]} == {_nid(c) for c in [*eight, ninth]}
    assert web["edges"][0]["why"] == "Works at Harbour, with 8 others"
    assert web["ways"] == [{"way": "company", "label": "Same company", "people": 9, "slot": 0}]


def test_three_hundred_sharing_a_tag_are_one_hub_not_a_hairball(client, session):
    for i in range(300):
        session.add(Contact(name=f"Person {i:03d}", fields=json.dumps([{"label": "Tags", "value": "club"}])))
    session.commit()
    web = _web(client)
    assert len(web["nodes"]) == 301 and len(web["edges"]) == 300 and web["total"] == 300


def test_group_by_a_trait_names_each_persons_group(client):
    _make(client, "Tilda Moss", company="Harbour", emails=["t@harbour.example"], fields=[("Tags", "chess")])
    _make(client, "rowan vale")

    def by(group):
        return {n["preview"]: n["category"] for n in _web(client, group)["nodes"]}

    assert by("company") == {"Tilda Moss": "Harbour", "rowan vale": "No company"}
    assert by("tag") == {"Tilda Moss": "chess", "rowan vale": "No tag"}
    assert by("email") == {"Tilda Moss": "harbour.example", "rowan vale": "No email domain"}
    assert by("initial") == {"Tilda Moss": "T", "rowan vale": "R"}
    assert _web(client, "company")["categories"] == ["Harbour", "No company"]


def test_a_private_contact_is_never_drawn_counted_or_named(client, unlocked_vault):
    a = _make(client, "Tilda Moss", company="Harbour")
    _make(client, "Morgan Vale", company="Harbour", is_private=True)
    for _ in ("open", "locked"):
        web = _web(client)
        assert [n["id"] for n in web["nodes"]] == [_nid(a)] and web["edges"] == [] and web["total"] == 1 and web["ways"] == []
        assert "Morgan" not in json.dumps(web)
        vault.close()


def test_a_private_space_stays_shut(client):
    spacelock.close_all()
    token = client.post("/auth/setup", json={"password": "first-pass"}).json()["token"]
    client.headers.update({"X-Auth-Token": token})
    try:
        space = client.post("/spaces", json={"name": "Vault", "is_private": True}).json()["id"]
        opened = client.post("/private-spaces/unlock", json={"secret": "first-pass"})
        assert opened.status_code == 200
        _make(client, "Morgan Vale", company="Harbour", headers={"X-Workspace-ID": space})
        _make(client, "Tilda Moss", company="Harbour")
        assert [n["preview"] for n in _web(client, headers={"X-Workspace-ID": "default"})["nodes"]] == ["Tilda Moss"]
        shut = client.post("/private-spaces/lock", json={})
        assert shut.status_code == 200
        for where in ("default", "all", space):
            got = client.get("/graph/contacts", headers={"X-Workspace-ID": where})
            assert "Morgan" not in got.text, where
    finally:
        spacelock.close_all()


def test_the_list_says_company_tags_and_sorts_by_connections_and_mentions(client, session):
    a = _make(client, "Ada Pike")
    b = _make(client, "Bea Holt", company="Harbour", fields=[("Tags", "chess, climbing")])
    c = _make(client, "Cy Moor", company="Harbour")
    d = _make(client, "Dee Ash", fields=[("Group", "chess")])
    session.add(EntityMention(entity_id=a["entity_id"], entry_id=_note(client, "Ada came round")))
    session.commit()

    def listed(sort):
        return client.get("/contacts", params={"sort": sort}).json()["contacts"]

    rows = {r["name"]: r for r in listed("az")}
    assert rows["Bea Holt"]["company"] == "Harbour" and rows["Bea Holt"]["tags"] == ["chess", "climbing"]
    assert rows["Ada Pike"]["company"] == "" and rows["Ada Pike"]["mentioned_at"]
    assert [r["id"] for r in listed("connected")] == [b["id"], c["id"], d["id"], a["id"]]
    assert listed("connected")[0]["connections"] == 2
    assert listed("mentioned")[0]["id"] == a["id"]


def test_the_graph_offers_the_web_and_two_places_open_it():
    """Source text: the scripts run in no browser under pytest (the browser half is the sweep's)."""
    assert "See the web" in frontend_text("contact-page.js") and "contacts-web" in frontend_text("app-features.js")
    assert "/graph/contacts" in frontend_text("graph-contacts.js")
