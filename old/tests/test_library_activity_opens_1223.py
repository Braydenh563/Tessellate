"""L-ui-modernisation-3254: pressing an Activity row opens the thing it is about; the dialog is for what has nowhere to go."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_a_row_names_what_it_is_about(client):
    made = client.post("/documents", json={"title": "Roof quote", "content": "# Roof"}).json()
    rows = [i for i in client.get("/library").json()["items"] if i["kind"] == "activity"]
    assert any(r["thing"] == "document" and r["thing_id"] == made["id"] for r in rows), rows
    client.delete(f"/documents/{made['id']}")
    rows = [i for i in client.get("/library").json()["items"] if i["kind"] == "activity"]
    assert all(r["thing_id"] is None for r in rows if r["title"].startswith(("Deleted", "Purged"))), rows


def test_a_press_opens_it():
    text = frontend_text("library-cards.js")
    at = text.index('} else if (item.kind === "activity") {')
    branch = text[at : text.index('} else if (item.kind === "archived")', at)]
    assert "openThing(item.thing, item.thing_id)" in branch
    assert "showDetailDialog" in branch
