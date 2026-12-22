"""A contact's birthday reaches the calendar (L-general-4686); contacts come in and go out as .vcf (L-general-4687)."""

from __future__ import annotations

from datetime import date

from tessellate.core import birthday, vcard

CARD = """BEGIN:VCARD\r
VERSION:2.1\r
N;CHARSET=UTF-8;ENCODING=QUOTED-PRINTABLE:=C3=89;Ren=C3=\r
=A9e;;;\r
item1.TEL;TYPE=CELL:+44 7700 900123\r
EMAIL:renee@example.org\r
ADR;TYPE=HOME:;;1 High St;York;;YO1;\r
BDAY:--0229\r
PHOTO;VALUE=URL:http://example.invalid/p.jpg\r
NOTE:met at the\r
  climbing wall\\, twice\r
END:VCARD\r
"""


def _up(client, path, text, **data):
    return client.post(f"/contacts/vcf/{path}", files={"file": ("a.vcf", text.encode(), "text/vcard")}, data=data)


def test_a_birthday_is_read_from_words_and_iso():
    assert birthday.parse("28 December") == "--12-28"
    assert birthday.parse("December 28th, 1990") == birthday.parse("19901228") == "1990-12-28"
    assert birthday.parse("1604-12-28") == "--12-28"
    assert birthday.parse("3/4") == "" and birthday.parse("31 February") == ""
    assert birthday.falls("--02-29", date(2027, 2, 1), date(2027, 3, 1)) == [(date(2027, 2, 28), None)]
    assert birthday.falls("2000-02-29", date(2028, 2, 1), date(2028, 3, 1)) == [(date(2028, 2, 29), 28)]


def test_the_field_and_an_older_free_field_both_reach_the_year(client):
    client.post("/contacts", json={"name": "Sara", "birthday": "1990-12-28"})
    client.post("/contacts", json={"name": "Mia", "fields": [{"label": "Birthday", "value": "29 December"}]})
    client.post("/contacts", json={"name": "Hidden", "birthday": "--12-30", "is_private": True})
    found = client.get("/contacts/birthdays?start=2026-12-01&end=2026-12-31").json()["birthdays"]
    assert [(b["name"], b["day"], b["age"]) for b in found] == [("Sara", "2026-12-28", 36), ("Mia", "2026-12-29", None)]
    refused = client.post("/contacts", json={"name": "X", "birthday": "soon"})
    assert refused.status_code == 422


def test_a_card_is_read_without_its_picture():
    cards, skipped = vcard.read(CARD + "BEGIN:VCARD\r\nEND:VCARD\r\n")
    assert skipped == 1 and len(cards) == 1
    card = cards[0]
    assert card["name"] == "Renée É" and card["birthday"] == "--02-29"
    assert card["description"] == "met at the climbing wall, twice"
    assert [d["kind"] for d in card["details"]] == ["phone", "email", "address"]
    assert "example.invalid" not in str(card)


def test_preview_then_import_fills_a_match_and_exports_back(client):
    held = client.post("/contacts", json={"name": "renée é", "details": [{"kind": "email", "value": "renee@example.org"}]}).json()
    two = CARD + "BEGIN:VCARD\r\nFN:New Person\r\nTEL:123456789\r\nEND:VCARD\r\n"
    rows = _up(client, "preview", two).json()["rows"]
    assert [r["status"] for r in rows] == ["more", "new"] and rows[0]["contact_id"] == held["id"]
    after = client.get("/contacts").json()
    assert after["total"] == 1, "a preview writes nothing"
    done = _up(client, "import", two).json()
    assert len(done["added"]) == 1 and done["changed"][0]["id"] == held["id"]
    assert done["changed"][0]["before"]["birthday"] == ""
    assert [r["status"] for r in _up(client, "preview", two).json()["rows"]] == ["same", "same"]
    out = client.get("/contacts/export.vcf").text
    assert "BDAY:--02-29" in out and "FN:New Person" in out
    assert len(vcard.read(out)[0]) == 2


def test_a_file_that_is_not_contacts_or_too_big_is_refused(client):
    assert _up(client, "preview", "hello").status_code == 422
    assert _up(client, "preview", "BEGIN:VCARD" + "x" * (vcard.MAX_BYTES + 1)).status_code == 413
