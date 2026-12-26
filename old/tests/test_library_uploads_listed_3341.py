"""A file uploaded to the Library is in the Library's list, under All as under Files (L-general-3341).

`GET /library` listed the files attached to notes and the pictures uploaded, and no uploaded PDF: All said
"Everything" over a count that left it out. An upload and an attachment are two tables whose ids meet, so
every action on the card asks the table its row came from.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tessellate.core.database import MediaUpload
from tests._app_js import _block, script_file_text

PNG = b"\x89PNG\r\n\x1a\n" + b"x" * 40
PDF = b"%PDF-1.4\n%lease\n"


def _upload(client, name: str, body: bytes, mime: str, **more) -> dict:
    got = client.post("/media/upload", files={"file": (name, body, mime)}, data=more or {"direct": "true"})
    assert got.status_code == 200, got.text
    return got.json()


def _items(client, q: str = "") -> list[dict]:
    return client.get("/library", params={"q": q}).json()["items"]


def test_an_uploaded_pdf_is_listed_and_counted_as_a_file(client):
    pdf = _upload(client, "lease.pdf", PDF, "application/pdf")
    picture = _upload(client, "shot.png", PNG, "image/png")
    body = client.get("/library").json()
    rows = {(i["kind"], i.get("source"), i["id"]): i for i in body["items"]}
    row = rows[("file", "media", pdf["id"])]
    assert row["title"] == "lease.pdf" and row["entry_id"] is None and row["url"] == pdf["url"]
    assert row["detail"].endswith("PDF") and row["size"] == len(PDF)
    assert ("image", "media", picture["id"]) in rows and ("file", "media", picture["id"]) not in rows
    assert body["counts"]["file"] == 1 and body["overview"]["files"] == 1
    assert body["overview"]["attachment_bytes"] == len(PDF)


def test_the_search_finds_it_by_name(client):
    pdf = _upload(client, "zebralease.pdf", PDF, "application/pdf")
    assert [i["id"] for i in _items(client, "zebralease") if i["kind"] == "file"] == [pdf["id"]]
    assert not [i for i in _items(client, "nothingnamedthis") if i["kind"] == "file"]


def test_a_boards_own_file_stays_out_of_the_list(client):
    _upload(client, "board.pdf", PDF, "application/pdf", board="true")
    assert not [i for i in _items(client) if i["kind"] == "file"]


def test_two_hundred_newer_pictures_do_not_push_a_file_out(client, session):
    pdf = _upload(client, "old.pdf", PDF, "application/pdf")
    session.add_all(MediaUpload(filename=f"p{n}.PNG", original_name=f"p{n}.png") for n in range(210))
    session.commit()
    rows = _items(client)
    assert [i["id"] for i in rows if i["kind"] == "file"] == [pdf["id"]]
    assert sum(i["kind"] == "image" for i in rows) == 200


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_each_card_asks_the_table_its_row_came_from():
    door = _block(script_file_text("library-render.js"), "libraryActions.door = (item) => {", "\n};\n")
    parse = _block(script_file_text("obj-ref.js"), "  function objParseKey(text) {", "\n  }\n")
    script = f"""const libraryActions = {{}};
{door}
}};
{parse}
  }}
process.stdout.write(JSON.stringify([
  libraryActions.door({{ kind: "file", id: 5 }}),
  libraryActions.door({{ kind: "file", source: "media", id: 5, url: "/media/ab.pdf" }}),
  libraryActions.door({{ kind: "image", source: "media", id: 6, thumb_url: "/media/ab.png" }}),
  libraryActions.door({{ kind: "image", source: "attachment", id: 7 }}),
  ["file:5", "file:media:5", "image:media:6", "image:attachment:7", "note:8"].map(objParseKey),
]));"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr
    attached, upload, picture, on_note, keys = json.loads(out.stdout)
    assert attached == {"get": "/files/5", "del": "/files/5", "restore": "/files/restore"}
    assert upload == {"get": "/media/ab.pdf", "del": "/media/5", "restore": "/media/restore"}
    assert picture == {"get": "/media/ab.png", "del": "/media/6", "restore": "/media/restore"}
    assert on_note == {"get": "/files/7", "del": "/files/7", "restore": "/files/restore"}
    assert [f"{k['kind']}:{k['id']}" for k in keys] == ["file:5", "upload:5", "image:6", "file:7", "note:8"]


def test_the_menu_the_selection_and_opening_all_use_that_door():
    menu = script_file_text("library-render.js")
    assert "`/files/${item.id}`" not in menu.replace(_block(menu, "libraryActions.door = (item) => {", "\n};\n"), "")
    chosen = script_file_text("library-create-skills.js")
    assert "libraryActions.door(item)" in chosen and "`/files/${item.id}`" not in chosen
    #: The card opens through the app's one opener, which finds an upload's address by its table (things-open.js).
    assert "item.kind, item.id, item)" in script_file_text("library-cards.js")
    assert "routeHashFor(kind, id, item.source || item.store)" in script_file_text("things-open.js")
    assert 'item.kind === "file" && item.source !== "media"' in script_file_text("citation-peek.js")
