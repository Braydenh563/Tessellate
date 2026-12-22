"""The words in a file are found by search as soon as the background read has stored them (found by scripts/soak.js:
they were in the notebook and in no index row until the next start, and for the file's own row until a rebuild)."""

from __future__ import annotations

from sqlalchemy import text

from tessellate.ai import docreader
from tessellate.api import routes_files
from tessellate.core import ocr
from tessellate.core.database import Attachment, MediaUpload
from tessellate.search import index


def _hits(client, word: str) -> set[str]:
    reply = client.get("/search", params={"q": word, "hybrid": "false"})
    assert reply.status_code == 200
    return {hit["kind"] for hit in reply.json()["hits"]}


def _attached(client, monkeypatch) -> int:
    monkeypatch.setattr(routes_files.docreader, "read_in_background", lambda fid: None)
    note = client.post("/entries", json={"content": "host"}).json()
    made = client.post(f"/entries/{note['id']}/files", files={"file": ("h.txt", b"the quellwort paragraph", "text/plain")}).json()
    return made["attachments"][0]["id"]


def test_an_attached_files_words_find_the_file_and_its_note(client, monkeypatch) -> None:
    docreader.read_document_and_store(_attached(client, monkeypatch))
    assert _hits(client, "quellwort") >= {"note", "file"}


def test_a_pictures_read_words_find_the_picture(client, session, monkeypatch, tmp_path) -> None:
    upload = MediaUpload(filename="a.png", original_name="a.png")
    session.add(upload)
    session.commit()
    monkeypatch.setattr(ocr, "extract_text", lambda path: "the quellwort sign")
    ocr.extract_and_store(upload.id, tmp_path / "a.png")
    assert _hits(client, "quellwort") == {"image"}


def test_a_start_mends_the_files_read_before(client, session, monkeypatch) -> None:
    file_id = _attached(client, monkeypatch)
    session.execute(text("UPDATE attachments SET ocr_text = 'the quellwort paragraph' WHERE id = :id"), {"id": file_id})
    session.commit()
    assert session.get(Attachment, file_id) is not None and _hits(client, "quellwort") == set()
    mended = index.reconcile_note_files(session)
    session.commit()
    again = index.reconcile_note_files(session)
    assert mended is True and again is False and _hits(client, "quellwort") >= {"note", "file"}
