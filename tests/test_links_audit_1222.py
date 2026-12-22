"""Source text: the picker, splice and dialog tests read the script, as each needs a browser; the rest drive routes.

Link faults from the 2026-12-22 audit (b1, b2, c1, a1)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from tessellate.core import vault

FRONTEND = Path(__file__).resolve().parent.parent / "frontend/js"


def _js(name):
    return (FRONTEND / name).read_text(encoding="utf-8")


@pytest.fixture(autouse=True)
def open_vault(session):
    vault.close()
    vault.create(session, "test-passphrase")
    session.commit()
    yield
    vault.close()


def _note(client, content):
    response = client.post("/entries", json={"content": content})
    assert response.status_code == 201, response.text
    return response.json()


def _private(client, entry_id):
    response = client.post(f"/entries/{entry_id}/privacy", json={"private": True})
    assert response.status_code == 200, response.text


def _document(client, title, content=""):
    response = client.post("/documents", json={"title": title, "content": content})
    assert response.status_code == 201, response.text
    return response.json()


def _content(client, kind, item_id):
    return client.get(f"/{kind}/{item_id}").json()["content"]


def test_a_private_mind_map_leaves_every_notes_connections_and_references_working(client):
    note = _note(client, "The roof quote")
    other = _note(client, "Another note")
    board = client.post("/whiteboard/boards", json={"name": "The house", "type": "map"}).json()
    placed = client.post(
        "/whiteboard/objects",
        json={"board_id": board["id"], "kind": "note", "x": 0, "y": 0, "width": 200, "height": 60, "data": {"ref_id": note["id"]}},
    )
    assert placed.status_code in (200, 201), placed.text
    _private(client, board["id"])

    for entry in (note, other):
        for path in ("connections", "references"):
            response = client.get(f"/entries/{entry['id']}/{path}")
            assert response.status_code == 200, f"{path}: {response.text}"
    response = client.get(f"/entries/{note['id']}/references")
    assert response.json()["items"] == []


def test_referenced_by_lists_the_notes_that_link_here(client):
    target = _note(client, "Things to eat")
    linker = _note(client, "Dinner plans")
    response = client.post(f"/entries/{linker['id']}/links", json={"target_id": target["id"]})
    assert response.status_code == 200

    rows = client.get(f"/entries/{target['id']}/references").json()["items"]
    assert [(r["kind"], r["id"], r["how"]) for r in rows] == [("note", linker["id"], "links to it")]
    counts = client.get("/entries/reference-counts", params={"ids": target["id"]}).json()
    assert counts["counts"][str(target["id"])]["total"] == 1


def test_a_link_to_a_binned_note_or_document_is_found_in_the_bin(client):
    note = _note(client, "Japan trip\n\nFlights")
    doc = _document(client, "Packing list")
    response = client.delete(f"/entries/{note['id']}")
    assert response.status_code == 200
    response = client.delete(f"/documents/{doc['id']}")
    assert response.status_code in (200, 204)

    found = client.get("/entries/wiki/missing", params={"name": "japan trip"}).json()
    assert found["binned"] == {"kind": "note", "id": note["id"], "title": "Japan trip"}
    found = client.get("/entries/wiki/missing", params={"name": "Packing list"}).json()
    assert found["binned"] == {"kind": "document", "id": doc["id"], "title": "Packing list"}
    response = client.get("/entries/wiki/missing", params={"name": "Nowhere"})
    assert response.json()["binned"] is None


def test_a_locked_answer_is_the_same_whether_or_not_a_private_note_has_the_name(client):
    note = _note(client, "VIOLETOTTER plan")
    binned = _note(client, "Old secret")
    _private(client, note["id"])
    _private(client, binned["id"])
    client.delete(f"/entries/{binned['id']}")

    response = client.get("/entries/wiki/missing", params={"name": "VIOLETOTTER plan"})
    assert response.json()["unchecked"] is False
    vault.close()
    real = client.get("/entries/wiki/missing", params={"name": "VIOLETOTTER plan"}).json()
    made_up = client.get("/entries/wiki/missing", params={"name": "No such thing"}).json()
    assert real == made_up == {"binned": None, "unchecked": True}
    response = client.get("/entries/wiki/missing", params={"name": "Old secret"})
    assert response.json() == made_up


def test_renaming_a_document_offers_its_links_and_one_undo_puts_them_back(client):
    target = _document(client, "Alpha page")
    holder_doc = _document(client, "Beta page", "See [[Alpha page]] and ![[alpha page#Intro|there]].")
    holder_note = _note(client, "Read [[Alpha page]] first")
    response = client.put(f"/documents/{target['id']}", json={"title": "Gamma page"})
    assert response.status_code == 200

    url = f"/documents/{target['id']}/wiki-rename"
    preview = client.post(url, json={"old": "Alpha page", "preview": True}).json()
    assert (preview["old"], preview["new"], preview["notes"], preview["documents"]) == ("Alpha page", "Gamma page", 1, 1)
    assert "[[Alpha page]]" in _content(client, "documents", holder_doc["id"])

    done = client.post(url, json={"old": "Alpha page"}).json()
    assert done["rewritten"] == 2
    assert _content(client, "documents", holder_doc["id"]) == "See [[Gamma page]] and ![[Gamma page#Intro|there]]."
    assert _content(client, "entries", holder_note["id"]) == "Read [[Gamma page]] first"
    linked = client.get(f"/documents/{target['id']}/backlinks").json()["links"]
    assert len(linked) == 2

    for row in done["documents"]:
        response = client.post(f"/documents/{row['id']}/revisions/{row['revision_id']}/restore")
        assert response.status_code == 200
    for row in done["notes"]:
        response = client.post(f"/entries/{row['id']}/history/{row['revision_id']}/restore")
        assert response.status_code == 200
    assert "[[Alpha page]]" in _content(client, "documents", holder_doc["id"])
    assert _content(client, "entries", holder_note["id"]) == "Read [[Alpha page]] first"


def test_renaming_a_note_rewrites_the_documents_that_name_it_too(client):
    target = _note(client, "Theta plan")
    doc = _document(client, "Index", "Start at [[Theta plan]].")
    saved = client.put(f"/entries/{target['id']}", json={"content": "Iota plan"}).json()
    assert saved["wiki_rename"] == {"old": "Theta plan", "new": "Iota plan", "notes": 0, "documents": 1}

    done = client.post(f"/entries/{target['id']}/wiki-rename", json={"old": "Theta plan"}).json()
    assert done["rewritten"] == 1
    assert _content(client, "documents", doc["id"]) == "Start at [[Iota plan]]."


def test_renaming_a_map_offers_the_links_written_by_name(client):
    board = client.post("/whiteboard/boards", json={"name": "House jobs", "type": "map"}).json()
    note = _note(client, "See [[House jobs]]")
    response = client.put(f"/whiteboard/boards/{board['id']}", json={"title": "Home jobs"})
    assert response.status_code == 200

    url = f"/entries/{board['id']}/wiki-rename"
    response = client.post(url, json={"old": "House jobs", "preview": True})
    assert response.json()["notes"] == 1
    response = client.post(url, json={"old": "House jobs"})
    assert response.json()["rewritten"] == 1
    assert _content(client, "entries", note["id"]) == "See [[Home jobs]]"


def test_an_old_name_another_item_still_answers_to_is_not_rewritten(client):
    first = _document(client, "Notes")
    _document(client, "Notes")
    holder = _note(client, "See [[Notes]]")
    client.put(f"/documents/{first['id']}", json={"title": "Old notes"})
    url = f"/documents/{first['id']}/wiki-rename"
    response = client.post(url, json={"old": "Notes", "preview": True})
    assert response.json()["notes"] == 0
    response = client.post(url, json={"old": "Notes"})
    assert response.json()["rewritten"] == 0
    assert _content(client, "entries", holder["id"]) == "See [[Notes]]"


# --- the screens (driven in the app too; these hold the shape) ---


def test_the_note_picker_leaves_out_what_the_caller_excludes():
    source = _js("library-pick.js")
    notes = re.search(r"const notes = \(\) =>.*?;\n", source, re.S).group(0)
    assert "exclude" in notes


def test_every_board_rename_offers_the_links_written_by_name():
    #: The open board's name field, the map's root topic, the gallery and Suggest a name.
    assert _js("whiteboard-boards.js").count("offerWikiRename(") == 2
    assert "offerWikiRename(" in _js("boards-gallery.js")
    assert "offerWikiRename(" in _js("whiteboard-pan.js")


def test_a_splice_does_not_reopen_the_link_menu():
    """CodeMirror raises `input` before the caret moves past the inserted link."""
    source = _js("editor.js")
    splice = re.search(r"^function editorSplice\(.*?^}", source, re.S | re.M).group(0)
    handler = re.search(r"^function editorHandleInput\(.*?^}", source, re.S | re.M).group(0)
    assert "editorSplice.writing" in splice and "editorSplice.writing" in handler


def test_a_missing_link_asks_the_server_before_offering_to_create():
    offer = _js("editor-inline-ai.js")
    assert "/entries/wiki/missing" in offer
    assert 'chip("Create"' not in _js("notes-list.js")


def test_the_new_screens_name_no_private_note():
    assert "Private notes are locked, so they were not looked through." in _js("editor-inline-ai.js")
