"""An imported vault's [[links]] are link rows, so the Graph counts and draws them (not only the note's own text)."""

from __future__ import annotations

from tessellate.core.database import EntryLink

VAULT = {
    "v/Garden/Soil.md": b"Feed it with [[Compost]] and [[Kitchen/Bread|the loaf]].\n",
    "v/Garden/Compost.md": b"Turn weekly. See [[Soil#Beds]] and [[Bread]].\n",
    "v/Kitchen/Bread.md": b"# Rye starter\nAfter [[Garden/Soil]].\n",
}


def _import(client, vault=VAULT):
    parts = [("files", (name, data, "application/octet-stream")) for name, data in vault.items()]
    return client.post("/import/app?source=obsidian", files=parts).json()


def _edges(client) -> set[frozenset[int]]:
    return {frozenset((e["source"], e["target"])) for e in client.get("/graph").json()["edges"] if e["kind"] == "link"}


def test_the_graph_counts_the_links_an_import_wrote(client, session):
    _import(client)
    assert session.query(EntryLink).count() == 3
    assert len(_edges(client)) == 3


def test_a_link_to_a_note_already_here_is_made_too(client, session):
    _import(client, {"v/Old.md": b"Old page.\n"})
    _import(client, {"w/New.md": b"Follows [[Old]].\n"})
    assert len(_edges(client)) == 1
