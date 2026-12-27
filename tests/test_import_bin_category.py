"""A note binned by an import's Undo comes back from the Bin in the folder's category, however it is brought back."""

from __future__ import annotations

from tessellate.core.database import Category, Entry

VAULT = {"v/Garden/Soil.md": b"Compost the beds.\n", "v/Garden/Seeds.md": b"Sow in March.\n", "v/Kitchen/Bread.md": b"Rye starter.\n"}


def _import(client):
    parts = [("files", (name, data, "application/octet-stream")) for name, data in VAULT.items()]
    return client.post("/import/app?source=obsidian", files=parts).json()


def _filed(client) -> dict[str, str]:
    return {e["content"].splitlines()[0]: e["category"] for e in client.get("/entries").json()}


def _ids(session) -> list[int]:
    return [i for (i,) in session.query(Entry.id).order_by(Entry.id)]


def test_binned_by_undo_then_restored_one_by_one_keeps_the_category(client, session):
    report = _import(client)["report"]
    before = _filed(client)
    client.post(f"/import/reports/{report}/undo")
    for entry_id in _ids(session):
        client.post(f"/entries/{entry_id}/restore")
    assert _filed(client) == before


def test_undo_removes_the_made_categories_and_redo_brings_them(client, session):
    report = _import(client)["report"]
    before = _filed(client)
    client.post(f"/import/reports/{report}/undo")
    assert not session.query(Category).filter(Category.name.in_(["Garden", "Kitchen"])).count()
    client.post(f"/import/reports/{report}/redo")
    assert _filed(client) == before


def test_a_restored_note_does_not_keep_pulling_it_back(client, session):
    report = _import(client)["report"]
    client.post(f"/import/reports/{report}/undo")
    first = _ids(session)[0]
    client.post(f"/entries/{first}/restore")
    client.put(f"/entries/{first}", json={"category": "Elsewhere"})
    client.delete(f"/entries/{first}")
    client.post(f"/entries/{first}/restore")
    assert client.get(f"/entries/{first}").json()["category"] == "Elsewhere"
