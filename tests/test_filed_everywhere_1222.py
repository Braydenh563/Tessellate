"""A tag, a category or a property on a document, a picture, a note's file or a recording is counted, found and
used as a filter, the way a note's is (L-general-4609, L-general-4637)."""

from __future__ import annotations

import sqlite3

import pytest

from tessellate.core import deps
from tessellate.core.database import Attachment, Document, Entry, MediaUpload, Recording
from tessellate.search import index as search_index

KINDS = ("document", "media", "attachment", "recording")
#: What a hit's kind reads for each table's row below.
SHOWN = {"document": "document", "media": "image", "attachment": "file", "recording": "recording"}


@pytest.fixture()
def things(app_state):
    s = deps.get_db().session()
    note = Entry(content="The trip")
    s.add(note)
    s.flush()
    rows = {
        "document": Document(title="Plan", content="words"),
        "media": MediaUpload(filename="a.png", original_name="a.png"),
        "attachment": Attachment(entry_id=note.id, filename="t.pdf", stored_name="t.pdf", mime="application/pdf"),
        "recording": Recording(title="Talk", state="saved"),
    }
    s.add_all(rows.values())
    s.commit()
    ids = {kind: row.id for kind, row in rows.items()} | {"note": note.id}
    s.close()
    return ids


def _put(client, kind: str, row_id: int, **body) -> None:
    reply = client.post("/library/meta/bulk", json={"kind": kind, "ids": [row_id], **body})
    assert reply.status_code == 200, reply.text


def _found(client, q: str) -> set[tuple[str, int]]:
    return {(hit["kind"], hit["id"]) for hit in client.get("/search", params={"q": q, "hybrid": False, "limit": 50}).json()["hits"]}


@pytest.mark.parametrize("kind", KINDS)
def test_each_kind_is_found_by_its_tag_category_and_property_and_counted(client, things, kind) -> None:
    me = {(SHOWN[kind], things[kind])}
    _put(client, kind, things[kind], add=["holiday"], category="Travel", property_name="place", property_value="Lisbon")
    for q in ("holiday", "tag:holiday", "#holiday", "cat:Travel", "in:Travel", "place:lisbon", "Lisbon", "tag:holiday place:lisbon"):
        assert _found(client, q) == me, q
    assert _found(client, "cat:Work") == set() and _found(client, "place:oslo") == set()
    assert client.get("/tags").json()["holiday"] == 1 and client.get("/tags/overview").json()["elsewhere"] == {"holiday": 1}
    assert me & _found(client, "is:untagged") == set() and me <= _found(client, "tags:1")
    others = _found(client, "kind:document,image,file,recording,note -cat:Travel")
    assert others and not me & others
    #: Renamed and taken off everywhere, the search and the count with it.
    client.post("/tags/rename", json={"old": "holiday", "new": "summer"})
    assert _found(client, "tag:summer") == me and _found(client, "tag:holiday") == set()
    client.post("/tags/delete", json={"name": "summer"})
    assert _found(client, "tag:summer") == set() and me <= _found(client, "is:untagged")


def test_a_property_is_a_filter_with_numbers_days_and_a_minus(client) -> None:
    def note(words: str, **props) -> int:
        block = "".join(f"{name}: {value}\n" for name, value in props.items())
        return client.post("/entries", json={"content": f"---\n{block}---\n{words}", "tags": [], "category": "Home"}).json()["id"]

    one = note("Dune", status="reading", rating=4, bought="2026-01-05")
    two = note("Emma", status="read", rating=14, bought="2026-03-01")
    plain = note("Rating the 4 best books, reading status")
    ids = lambda q: {i for _, i in _found(client, q)}  # noqa: E731
    assert ids("status:reading") == {one} and ids("rating:4") == {one}
    assert ids("rating:>4") == {two} and ids("rating:>=4") == {one, two} and ids("bought:>2026-02") == {two}
    assert ids("dune status:reading") == {one} and ids("books status:reading") == set()
    assert ids("kind:note -status:reading") == {two, plain}
    assert ids('"status":"reading"') == {one}
    said = client.get("/search", params={"q": "status:reading"}).json()
    assert not [n for n in said.get("notices", []) if "No filter called" in n]
    assert "No filter called colour" in str(client.get("/search", params={"q": "colour:blue"}).json())


def test_a_category_alone_finds_its_notes_however_old_and_holds_the_ones_under_it(client) -> None:
    kept = client.post("/entries", json={"content": "Cells", "category": "Uni/Biology"}).json()["id"]
    s = deps.get_db().session()
    s.add_all([Entry(content=f"filler {i}") for i in range(260)])
    s.commit()
    s.close()
    assert ("note", kept) in _found(client, "cat:Uni/Biology") and ("note", kept) in _found(client, "cat:uni")


def test_a_thing_tagged_before_the_index_held_tags_is_found_after_a_start(client, things) -> None:
    _put(client, "media", things["media"], add=["holiday"])
    s = deps.get_db().session()
    s.connection().exec_driver_sql("UPDATE search_docs SET tags = '' WHERE kind = 'image'")
    s.commit()
    assert search_index.reconcile_filed(s) is True
    s.commit()
    assert search_index.reconcile_filed(s) is False
    s.close()
    assert _found(client, "tag:holiday") == {("image", things["media"])}


def test_deleting_a_category_leaves_its_files_and_recordings_unfiled(client, things) -> None:
    for kind in KINDS:
        _put(client, kind, things[kind], category="Travel")
    row = next(c for c in client.get("/categories").json() if c["name"] == "Travel")
    reply = client.delete(f"/categories/{row['id']}")
    assert reply.status_code == 200
    for kind in KINDS:
        assert client.get("/library/meta", params={"kind": kind, "ids": str(things[kind])}).json()["items"][0]["category"] is None


def test_an_older_database_gains_the_columns(tmp_path) -> None:
    from tessellate.core.database_manager import DatabaseManager

    path = tmp_path / "old.db"
    DatabaseManager(path).engine.dispose()
    con = sqlite3.connect(path)
    for table in ("attachments", "recordings"):
        for column in ("tags", "properties"):
            con.execute(f"ALTER TABLE {table} DROP COLUMN {column}")
    con.commit()
    con.close()
    DatabaseManager(path).engine.dispose()
    con = sqlite3.connect(path)
    for table in ("attachments", "recordings"):
        assert {"tags", "category_id", "properties"} <= {row[1] for row in con.execute(f"PRAGMA table_info({table})")}
    con.close()


def test_each_list_sends_what_its_rows_are_filed_under(client, things) -> None:
    for kind in KINDS:
        _put(client, kind, things[kind], add=["été"], category="Travel", property_name="Place", property_value="Lisbon")
    for path in ("/documents", "/media", "/recordings", "/files/gallery"):
        reply = client.get(path)
        assert reply.status_code == 200, path
        body = reply.json()
        rows = body if isinstance(body, list) else next(v for v in body.values() if isinstance(v, list))
        row = next(r for r in rows if r.get("tags"))
        #: A document's properties are its front matter, where each name holds a list.
        place = row["properties"]["Place"]
        assert (row["tags"], row["category"], place) == (["été"], "Travel", ["Lisbon"] if path == "/documents" else "Lisbon"), path
    assert {kind for kind, _ in _found(client, "tag:été")} == set(SHOWN.values())
