"""Source text: which words open the menu is browser wiring; what the server says about shared traits is asked of it.

The owner, 2026-12-24: "I want to be able to select [two names] and make contacts for them", "highlight a word and
set it as a new contact or add to an existing contact", and contacts "linked together by all their traits".

A name on Promises and the words marked anywhere open one menu (person-menu.js), and a contact's page says who shares
its company, address or workplace email."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from tests._app_js import frontend_text

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"
NODE = shutil.which("node")


def _contact(client, name, **more) -> dict:
    made = client.post("/contacts", json={"name": name, **more})
    assert made.status_code == 201, made.text
    return made.json()


def _field(label, value) -> dict:
    return {"label": label, "value": value}


def test_a_contact_page_says_who_shares_its_company_address_or_workplace(client):
    ada = _contact(
        client,
        "Ada Pike",
        fields=[_field("Company", "Harbour  Ltd"), _field("Birthday note", "June")],
        details=[{"kind": "email", "value": "ada@harbour.example"}, {"kind": "email", "value": "ada@gmail.com"}],
    )
    sam = _contact(client, "Sam Lee", fields=[_field("company", "harbour ltd"), _field("Birthday note", "June")])
    _contact(client, "Mo Reed", details=[{"kind": "email", "value": "mo@gmail.com"}])
    zed = _contact(client, "Zed Orr", details=[{"kind": "email", "value": "zed@HARBOUR.example"}])
    shared = client.get(f"/contacts/{ada['id']}").json()["in_common"]
    assert [(row["label"], row["value"], [c["id"] for c in row["contacts"]]) for row in shared] == [
        ("Company", "Harbour Ltd", [sam["id"]]),
        ("Email at", "harbour.example", [zed["id"]]),
    ]
    page = client.get(f"/contacts/{zed['id']}").json()
    assert page["in_common"][0]["contacts"][0]["name"] == "Ada Pike"


def test_a_private_contact_is_in_nobodys_list(client, unlocked_vault):
    ada = _contact(client, "Ada Pike", fields=[_field("Company", "Harbour")])
    hidden = _contact(client, "Hal Quill", fields=[_field("Company", "Harbour")], is_private=True)
    assert hidden["is_private"]
    for row in (ada, hidden):
        page = client.get(f"/contacts/{row['id']}").json()
        assert page["in_common"] == []


@pytest.mark.parametrize(
    ("words", "kind"),
    [
        ("Rowan", "name"),
        (" Gene's ", "name"),
        ("“Ludwig van B.”", "name"),
        ("gene@example.org,", "email"),
        ("+61 400 000 000", "phone"),
        ("(02) 5550 1234", "phone"),
        ("https://example.org/a", "link"),
        ("2026", ""),
        ("I still need to buy them a present", ""),
    ],
)
def test_marked_words_are_read_for_what_they_are(words, kind):
    text = (JS / "person-menu.js").read_text(encoding="utf-8")
    code = text[text.index("const LINK =") : text.index("const changed =")]
    run = subprocess.run([NODE, "-e", f"{code} console.log(kindOf(tidy({json.dumps(words)})))"], capture_output=True, text=True, check=True)
    assert run.stdout.strip() == kind


def test_a_name_on_promises_and_marked_words_open_the_one_menu():
    """Source text: the two openers are wired to the same menu, which only a browser could press."""
    assert re.search(r"personMenu\(person\.name, button, \{ first: \[shown\] \}\)", frontend_text("promises-view.js"))
    assert "personMenu(text," in frontend_text("selection-popup.js")
    assert '"/js/person-menu.js"' in frontend_text("lazy-entries.js")
