"""A code file keeps its real name through import and export (L-documents-208)."""

from __future__ import annotations

import io

import pytest

from tessellate.core import filetypes


def _import(client, name: str, body: bytes = b"x = 1\n"):
    r = client.post("/documents/import", files={"file": (name, io.BytesIO(body), "text/plain")})
    assert r.status_code == 201, r.text
    return r.json()


def _saved_name(client, doc_id: int) -> str:
    header = client.get(f"/documents/{doc_id}/export.md").headers["content-disposition"]
    return header.split('filename="')[1].split('"')[0]


@pytest.mark.parametrize("alias", [a for a, t in filetypes.ALIASES.items() if t not in ("md", "html")])
def test_every_alias_round_trips_its_file_name(client, alias):
    name = f"sample.{alias}"
    doc = _import(client, name)
    assert _saved_name(client, doc["id"]) == name


def test_a_typed_title_with_its_own_extension_is_not_doubled(client):
    made = client.post("/documents", json={"title": "a.tsx", "content": "x", "file_type": "ts"}).json()
    assert _saved_name(client, made["id"]) == "a.tsx"


def test_an_unrelated_extension_still_gets_the_type_extension(client):
    made = client.post("/documents", json={"title": "notes.py", "content": "x", "file_type": "js"}).json()
    assert _saved_name(client, made["id"]) == "notes.py.js"


def test_makefile_is_text_and_exports_as_makefile(client):
    doc = _import(client, "Makefile", b"all:\n\techo hi\n")
    assert doc["file_type"] == "makefile"
    assert _saved_name(client, doc["id"]) == "Makefile"


def test_a_plain_extension_still_drops_from_the_title(client):
    assert _import(client, "meeting.txt")["title"] == "meeting"


def test_an_unknown_text_file_imports_as_plain_text(client):
    """L-documents-212: `.kts` and a name with no extension are text."""
    for name in ("k.kts", "LICENSE", "a.zzq"):
        #: Its own words each: a file whose words are already a document saves no second copy (L-general-8512).
        doc = _import(client, name, f"some text in {name}\n".encode())
        assert doc["file_type"] == "txt" and doc["title"] == name


def test_a_binary_file_is_refused_even_with_a_code_name(client):
    """L-documents-225: control bytes never reach a card."""
    r = client.post("/documents/import", files={"file": ("bin.py", io.BytesIO(b"\x00\x01\x02abc"), "text/plain")})
    assert r.status_code == 415
    r = client.post("/documents/import", files={"file": ("x.exe", io.BytesIO(b"MZ\x00\x00" * 50), "x")})
    assert r.status_code == 415


@pytest.mark.parametrize(
    "name,kind",
    [("a.lua", "lua"), ("a.ps1", "ps1"), ("a.scala", "scala"), ("a.pl", "pl"), ("a.graphql", "graphql"), ("a.proto", "proto"),
     ("a.vue", "vue"), ("a.mts", "ts"), ("prod.env", "env"), ("n.ipynb", "json"), ("Makefile", "makefile")],
)
def test_source_files_with_no_reader_open_as_code_and_keep_their_name(client, name, kind):
    """L-documents-290: these used to import as plain text with the prose features on."""
    doc = _import(client, name, b"x\n")
    assert doc["file_type"] == kind
    assert _saved_name(client, doc["id"]) == name
