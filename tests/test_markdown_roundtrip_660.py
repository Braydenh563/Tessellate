"""L-general-660: your own Markdown export comes back into the same notebook
without doubling it, and a board's stub is not a note."""

from __future__ import annotations

import io
import zipfile

from tessellate.core.database import Entry


def _export_files(client):
    archive = zipfile.ZipFile(io.BytesIO(client.get("/export/markdown").content))
    return [(name, archive.read(name).decode()) for name in archive.namelist()]


def _upload(client, files):
    return client.post("/import/markdown", files=[("files", (n, b.encode(), "text/markdown")) for n, b in files])


def test_importing_your_own_export_adds_nothing(client):
    for text in ("Pasta: boil, sauce, eat.", "Call the dentist", "Ideas for the garden"):
        client.post("/entries", json={"content": text})
    files = _export_files(client)
    before = len(client.get("/entries").json())
    body = _upload(client, files).json()
    assert body["imported"] == 0
    assert body["already"] == len(files)
    assert len(client.get("/entries").json()) == before


def test_an_edited_note_still_comes_in(client):
    client.post("/entries", json={"content": "Original words"})
    name, text = _export_files(client)[0]
    body = _upload(client, [(name, text.replace("Original", "Changed"))]).json()
    assert body["imported"] == 1


def test_a_boards_stub_is_not_exported_as_a_note(client, session):
    client.post("/entries", json={"content": "A real note"})
    session.add(Entry(content="# Board 1", is_board=True))
    session.commit()
    names = [name for name, _ in _export_files(client)]
    assert len(names) == 1
    assert not any("board" in name.lower() for name in names)
