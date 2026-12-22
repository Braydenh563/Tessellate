"""Edges of sealing: ciphertext the key cannot open is never written over, an empty value is never sealed, and a
file that cannot be found counts as private."""

from __future__ import annotations

import os

from sqlalchemy import select
from sqlalchemy import text as sql

from tessellate.core import crypto, database, deps, recordings, vault
from tessellate.core.database import Bookmark, Document, MediaUpload, Recording
from tessellate.entry import private_files, private_once
from tessellate.repo import documents
from tests.test_private_sealed_columns import PASSWORD, _attach, _note, signed_in  # noqa: F401  (the fixture)


def _old_key_value(words: str) -> str:
    return crypto.encrypt(os.urandom(32), words)


def _stored(session, table, column, row_id):
    session.expire_all()
    return session.execute(sql(f"SELECT {column} FROM {table} WHERE id = :id"), {"id": row_id}).scalar()


def _forget_the_new_pass(session):
    """A notebook the earlier pass marked: that marker stays, only the newer one is gone."""
    session.execute(sql("DELETE FROM audit_log WHERE entity_type = :t"), {"t": private_once.MARK[1]})
    session.execute(sql("INSERT INTO audit_log (action, entity_type, entity_id, actor, detail, created_at) VALUES ('backfilled', 'private_copies', 0, 'user', '', CURRENT_TIMESTAMP)"))
    session.commit()


def test_a_value_another_key_sealed_is_left_as_it_lies(client, session):
    note = _note(client, private=True)
    old = _old_key_value('["from the older vault"]')
    session.execute(sql("UPDATE entries SET tags = :v, source_title = :v WHERE id = :id"), {"v": old, "id": note})
    _forget_the_new_pass(session)
    private_once.run(session)
    assert _stored(session, "entries", "tags", note) == old
    assert _stored(session, "entries", "source_title", note) == old
    row = session.get(database.Entry, note)
    database.unseal_row(row)
    session.commit()
    assert _stored(session, "entries", "tags", note) == old
    assert _stored(session, "entries", "source_title", note) == old


def test_a_locked_unseal_writes_no_placeholder_over_the_ciphertext(client, session):
    note = _note(client, private=True)
    session.execute(sql("UPDATE entries SET source_title = :v WHERE id = :id"), {"v": _old_key_value("t"), "id": note})
    session.commit()
    before = _stored(session, "entries", "source_title", note)
    vault.revoke_all()
    database.unseal_row(session.get(database.Entry, note))
    session.commit()
    assert _stored(session, "entries", "source_title", note) == before


def test_an_empty_value_is_never_sealed(client, session):
    space = client.post("/spaces", json={"name": "Quiet", "is_private": True}).json()["id"]
    client.post("/private-spaces/unlock", json={"secret": PASSWORD})
    made = client.post("/bookmarks", json={"url": "https://example.org/a"}, headers={"X-Workspace-ID": space})
    assert made.status_code < 300, made.text
    listed = client.get("/bookmarks", headers={"X-Workspace-ID": space}).json()[0]
    assert (listed["favicon"], listed["has_text"]) == ("", False)
    assert not crypto.is_encrypted(_stored(session, "bookmarks", "page_text", listed["id"]) or "")


def test_an_empty_already_sealed_reads_as_empty_after_the_pass(client, session):
    space = client.post("/spaces", json={"name": "Quiet", "is_private": True}).json()["id"]
    client.post("/private-spaces/unlock", json={"secret": PASSWORD})
    client.post("/bookmarks", json={"url": "https://example.org/a"}, headers={"X-Workspace-ID": space})
    sealed_empty = crypto.encrypt(vault.key(), "")
    session.execute(sql("UPDATE bookmarks SET favicon = :v, page_text = :v"), {"v": sealed_empty})
    _forget_the_new_pass(session)
    private_once.run(session)
    listed = client.get("/bookmarks", headers={"X-Workspace-ID": space}).json()[0]
    assert (listed["favicon"], listed["has_text"]) == ("", False)
    with database.impersonate_workspace(session, ""):
        assert session.scalar(select(Bookmark.has_icon)) is False


def test_a_picture_in_a_private_note_and_an_unknown_file_are_private(client, session):
    upload = client.post("/media/upload", files={"file": ("p.png", b"\x89PNG\r\n\x1a\n" + b"0" * 40, "image/png")})
    url = upload.json()["url"]
    assert not private_files.is_private_source(session, url)
    row = session.scalar(select(MediaUpload))
    row.in_private_note = True  # the flag, with the bytes still plain
    session.commit()
    assert private_files.is_private_source(session, url)
    assert private_files.is_private_source(session, "/files/999999")
    assert not private_files.is_private_source(session, "https://example.org/x.png")


def test_words_sealed_by_putting_a_picture_in_a_private_note_leave_the_log_too(client, session):
    upload = client.post("/media/upload", files={"file": ("p.png", b"\x89PNG\r\n\x1a\n" + b"0" * 40, "image/png")})
    row = session.scalar(select(MediaUpload))
    row.ocr_text = "Pemberton"
    session.commit()
    session.close()
    note = client.post("/entries", json={"content": "secret", "private": True}).json()["id"]
    body = {"content": f"secret ![x]({upload.json()['url']})"}
    answer = client.put(f"/entries/{note}", json=body)
    assert answer.status_code == 200
    path = deps.get_config().db_path
    for file in (path, path.parent / f"{path.name}-wal"):
        assert not file.exists() or b"Pemberton" not in file.read_bytes(), file.name


def test_a_private_owners_mark_notes_and_version_names_are_sealed(client, session):
    space = client.post("/spaces", json={"name": "Quiet", "is_private": True}).json()["id"]
    client.post("/private-spaces/unlock", json={"secret": PASSWORD})
    with database.impersonate_workspace(session, space):
        recording = Recording(workspace_id=space, markers=recordings.clean_markers([{"at": 1, "note": "Quillfeather"}]))
        document = Document(workspace_id=space, title="t", content="c")
        session.add_all([recording, document])
        session.commit()
        revision = documents.name_version(session, document, "Larkspur")
        session.commit()
        for table, column, row_id in (("recordings", "markers", recording.id), ("document_revisions", "name", revision.id)):
            assert crypto.is_encrypted(_stored(session, table, column, row_id)), f"{table}.{column}"
        session.expire_all()
        assert "Quillfeather" in session.get(Recording, recording.id).markers
        assert session.get(database.DocumentRevision, revision.id).name == "Larkspur"
    #: As an earlier build left them: readable, sealed by the one pass.
    session.execute(sql("UPDATE recordings SET markers = '[{\"at\": 1, \"note\": \"Ashcombe\"}]'"))
    session.execute(sql("UPDATE document_revisions SET name = 'Bracknell'"))
    _forget_the_new_pass(session)
    private_once.run(session)
    assert crypto.is_encrypted(_stored(session, "recordings", "markers", recording.id))
    assert crypto.is_encrypted(_stored(session, "document_revisions", "name", revision.id))


def test_a_waveform_holds_numbers_only():
    assert recordings.clean_peaks(["Quillfeather", 5, {"note": "Larkspur"}, 400, -3]) == "[5, 100, 0]"
