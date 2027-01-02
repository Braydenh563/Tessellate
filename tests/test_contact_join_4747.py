"""L-general-4747: two contacts for one person become one, and back again exactly. The one joined into keeps its
name; the other's words, log and other names come over. A private contact is never joined: the names it would
leave behind are in the open."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.core import vault
from tests._clock import pin_clock

NOW = datetime(2026, 12, 22, 10, 30)
PHONE = {"kind": "phone", "label": "", "value": "0412 555 019"}
EMAIL = {"kind": "email", "label": "Work", "value": "ann@example.com"}


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    pin_clock(monkeypatch, NOW)


def _make(client, name="Ann Lee", **extra):
    made = client.post("/contacts", json={"name": name, **extra})
    assert made.status_code == 201, made.text
    return made.json()


def _log(client, contact, text, notes=()):
    made = client.post(f"/contacts/{contact['id']}/interactions", json={"text": text, "note_ids": list(notes)})
    assert made.status_code in (200, 201), made.text
    return made.json()


def _page(client, contact_id):
    return client.get(f"/contacts/{contact_id}").json()


def _same(a: dict, b: dict) -> bool:
    drop = {"updated_at", "joined"}
    return {k: v for k, v in a.items() if k not in drop} == {k: v for k, v in b.items() if k not in drop}


def _join(client, into, other):
    return client.post(f"/contacts/{into}/join", json={"other_id": other})


def test_two_of_one_name_become_one_with_everything_from_both(client):
    note = client.post("/entries", json={"content": "Lease for the studio"}).json()["id"]
    a = _make(client, description="Runs the studio.", details=[PHONE], fields=[{"label": "Birthday", "value": "28 December 1990"}])
    b = _make(client, description="Met at the market.", details=[PHONE, EMAIL], fields=[{"label": "Birthday", "value": "28 December 1990"}, {"label": "Company", "value": "Lee and Co"}])
    _log(client, a, "Called about rent")
    _log(client, b, "Coffee", [note])
    before_a, before_b = _page(client, a["id"]), _page(client, b["id"])

    done = _join(client, a["id"], b["id"])
    assert done.status_code == 200, done.text
    one = done.json()
    assert one["id"] == a["id"] and one["name"] == "Ann Lee" and one["also_called"] == []
    assert one["description"] == "Runs the studio.\n\nMet at the market."
    assert one["details"] == [PHONE, EMAIL], "the number both had is kept once"
    assert [f["label"] for f in one["fields"]] == ["Birthday", "Company"]
    assert {i["text"] for i in one["log"]} == {"Called about rent", "Coffee"}
    assert next(i for i in one["log"] if i["text"] == "Coffee")["notes"][0]["id"] == note
    listed, gone = client.get("/contacts").json(), client.get(f"/contacts/{b['id']}")
    assert listed["total"] == 1 and gone.status_code == 404

    keep = a["id"]
    back = client.post(f"/contacts/{keep}/part", json=one["joined"])
    assert back.status_code == 200, back.text
    assert _same(_page(client, a["id"]), before_a) and _same(_page(client, b["id"]), before_b)
    assert _join(client, a["id"], b["id"]).status_code == 200, "and joined again"


def test_another_name_becomes_an_other_name_and_the_notes_follow(client):
    a, b = _make(client, "Ann Lee"), _make(client, "Annie L")
    client.post(f"/contacts/{b['id']}/names", json={"name": "Nan"})
    before_a, before_b = _page(client, a["id"]), _page(client, b["id"])
    one = _join(client, a["id"], b["id"]).json()
    assert set(one["also_called"]) == {"Annie L", "Nan"}
    parted = client.post(f"/contacts/{a['id']}/part", json=one["joined"])
    assert parted.status_code == 200, parted.text
    assert _same(_page(client, a["id"]), before_a) and _same(_page(client, b["id"]), before_b)


def test_an_undo_never_writes_over_a_later_change(client):
    a, b = _make(client), _make(client, description="Met at the market.")
    one = _join(client, a["id"], b["id"]).json()
    client.patch(f"/contacts/{a['id']}", json={"description": "Written since"})
    late = client.post(f"/contacts/{a['id']}/part", json=one["joined"])
    assert late.status_code == 409 and "changed" in late.json()["detail"]
    assert _page(client, a["id"])["description"] == "Written since"


def test_what_cannot_be_joined_says_why_and_changes_nothing(client, unlocked_vault):
    a, b = _make(client), _make(client, is_private=True)
    assert _join(client, a["id"], a["id"]).status_code in (400, 422)
    assert _join(client, a["id"], 9999).status_code == 404
    for one, two in ((a, b), (b, a)):
        no = _join(client, one["id"], two["id"])
        assert no.status_code == 409 and "private" in no.json()["detail"]
    kept = client.get("/contacts").json()
    assert kept["total"] == 2
    vault.close()
    named = client.post("/contacts/named", json={"name": "Ann Lee"}).json()["contacts"]
    assert [c["id"] for c in named] == [a["id"]], "a locked one is never said"


def test_a_form_can_ask_who_already_has_the_name(client):
    a = _make(client, "Ann Lee")
    client.post(f"/contacts/{a['id']}/names", json={"name": "Annie"})
    for asked in ("ann  lee ", "ANNIE"):
        found = client.post("/contacts/named", json={"name": asked}).json()["contacts"]
        assert [c["id"] for c in found] == [a["id"]], asked
    for body in ({"name": "Ann"}, {"name": "Ann Lee", "but": a["id"]}):
        found = client.post("/contacts/named", json=body).json()["contacts"]
        assert found == [], body


def test_a_birthday_comes_over_and_goes_back(client):
    """The birthday is a date of its own, beside the fields: joined, the one kept has it, and its own wins."""
    a, b = _make(client), _make(client, birthday="1990-12-28")
    before_b = _page(client, b["id"])
    joined = _join(client, a["id"], b["id"]).json()
    assert joined["birthday"] == before_b["birthday"] != ""
    parted = client.post(f"/contacts/{a['id']}/part", json=joined["joined"])
    assert parted.status_code == 200
    assert _page(client, a["id"])["birthday"] == ""
    assert _same(_page(client, b["id"]), before_b)

    c = _make(client, birthday="1985-03-02")
    assert _join(client, c["id"], b["id"]).json()["birthday"] == _page(client, c["id"])["birthday"] != before_b["birthday"]


def test_a_goal_keeps_its_person_when_two_contacts_are_joined_and_parted(client):
    kept, gone = _make(client, "Sam Reed"), _make(client, "Samuel Reed")
    goal = client.post("/goals", json={"title": "Move house", "items": [{"text": "Call"}, {"text": "Pack"}]}).json()
    call, pack = (step["id"] for step in goal["items"])
    links = f"/goals/{goal['id']}/links"
    for contact, step in ((gone, call), (gone, pack), (kept, pack)):
        client.post(links, json={"kind": "contact", "id": contact["id"], "item_id": step})

    def linked():
        return sorted((row["item_id"], row["id"]) for row in client.get("/goals").json()["goals"][0]["linked"])

    before = linked()
    joined = _join(client, kept["id"], gone["id"]).json()
    assert linked() == [(call, kept["id"]), (pack, kept["id"])], "each step names the one kept, once"
    client.post(f"/contacts/{kept['id']}/part", json=joined["joined"])
    assert linked() == before


def test_a_goal_link_taken_off_after_the_join_stays_off_when_parted(client):
    kept, gone = _make(client, "Sam Reed"), _make(client, "Samuel Reed")
    goal = client.post("/goals", json={"title": "Move house"}).json()
    client.post(f"/goals/{goal['id']}/links", json={"kind": "contact", "id": gone["id"]})
    joined = _join(client, kept["id"], gone["id"]).json()
    client.delete(f"/goals/{goal['id']}/links/contact/{kept['id']}")
    client.post(f"/contacts/{kept['id']}/part", json=joined["joined"])
    goals = client.get("/goals").json()["goals"]
    assert goals[0]["linked"] == []
