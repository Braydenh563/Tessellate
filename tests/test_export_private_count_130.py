"""L-general-130: an export says how many private notes it carries."""

import io
import json
import zipfile

import pytest

from tessellate.core import vault


@pytest.fixture(autouse=True)
def open_vault(session):
    vault.close()
    vault.create(session, "test-passphrase")
    session.commit()
    yield
    vault.close()


def _two_notes(client):
    client.post("/entries", json={"content": "plain note one"})
    secret = client.post("/entries", json={"content": "secret note two"}).json()
    response = client.post(f"/entries/{secret['id']}/privacy", json={"private": True})
    assert response.status_code == 200


def test_json_export_names_its_private_notes(client):
    _two_notes(client)
    response = client.get("/export/json")
    assert response.headers["X-Private-Notes"] == "1"
    assert json.loads(response.text)["private_notes"] == 1


def test_markdown_export_names_its_private_notes(client):
    _two_notes(client)
    assert client.get("/export/markdown").headers["X-Private-Notes"] == "1"


def test_an_export_with_none_says_zero(client):
    client.post("/entries", json={"content": "only a plain note"})
    assert client.get("/export/json").headers["X-Private-Notes"] == "0"


def test_the_app_is_told_how_many_before_it_writes(client):
    _two_notes(client)
    every = client.get("/export/private").json()
    chosen = client.get("/export/private?ids=1").json()
    assert (every, chosen) == ({"count": 1}, {"count": 0})


@pytest.mark.parametrize("path", ["/export/json", "/export/csv", "/export/markdown"])
def test_private_notes_can_be_left_out(client, path):
    _two_notes(client)
    whole = client.get(path)
    assert b"secret note two" in _text(whole)
    left = _text(client.get(f"{path}?leave_private=true"))
    assert b"secret note two" not in left and b"plain note one" in left
    #: Locked, leaving them out still works.
    vault.close()
    locked = client.get(f"{path}?leave_private=true")
    assert locked.status_code == 200


def _text(response) -> bytes:
    if response.headers["content-type"] != "application/zip":
        return response.content
    archive = zipfile.ZipFile(io.BytesIO(response.content))
    return b"".join(archive.read(name) for name in archive.namelist())


def _private_markdown(client) -> list:
    _two_notes(client)
    archive = zipfile.ZipFile(io.BytesIO(client.get("/export/markdown").content))
    files = {name: archive.read(name) for name in archive.namelist()}
    for note_id in (1, 2):
        client.delete(f"/entries/{note_id}")
        client.delete(f"/entries/{note_id}/purge")
    return [("files", (name, body, "text/markdown")) for name, body in files.items()]


def test_markdown_keeps_the_private_mark_through_an_import(client):
    files = _private_markdown(client)
    assert any(b"private: true" in body for _f, (_n, body, _t) in files)
    answer = client.post("/import/markdown", files=files).json()
    assert answer["imported"] == 2
    listed = client.get("/entries").json()
    listed = listed if isinstance(listed, list) else listed["entries"]
    sealed = [e for e in listed if "secret note two" in e["content"]]
    assert sealed and sealed[0]["is_private"] is True and "private:" not in sealed[0]["content"]


def test_a_locked_vault_leaves_a_private_file_out_and_says_why(client):
    files = _private_markdown(client)
    vault.close()
    answer = client.post("/import/markdown", files=files).json()
    assert answer["imported"] == 1
    assert "Unlock private notes" in answer["skipped"][0]


def test_the_obsidian_import_seals_it_too(client):
    files = _private_markdown(client)
    made = client.post("/import/app?source=obsidian", files=files)
    assert made.status_code == 201, made.text
    listed = client.get("/entries").json()
    listed = listed if isinstance(listed, list) else listed["entries"]
    assert [e["is_private"] for e in listed if "secret note two" in e["content"]] == [True]


def test_the_count_is_of_what_that_export_writes(client, session):
    """Review 2026-12-22: a private board was counted for Markdown and CSV's
    sake, though Markdown writes no board."""
    from tessellate.core.database import Entry

    session.add(Entry(content="a private board", is_board=True, is_private=True))
    session.commit()
    counts = {k: client.get(f"/export/private?kind={k}").json()["count"] for k in ("markdown", "json", "csv", "folder")}
    assert counts == {"markdown": 0, "json": 1, "csv": 1, "folder": 1}
