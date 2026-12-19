"""L-general-643: a private note's files are sealed like its text.

A file attached to a private note was stored in clear twice: its bytes in
`uploads/` and its extracted text in `attachments.ocr_text`, whether it was
attached after the note went private or before. Both then travelled in every
backup and in the plain bundle zip. Each test plants a canary in a file and
scans `uploads/`, every row of the database, a `POST /backups` copy and the
`POST /backups/bundle` zip for it in clear.
"""

from __future__ import annotations

import io
import sqlite3
import zipfile
from pathlib import Path

import pytest

from tessellate.ai import docreader
from tessellate.api import routes_files
from tessellate.core import backup, crypto, deps, sealed_files, vault

PASSWORD = "first-pass"
#: Plain bytes that must never reach the disk in clear: canaries, not credentials.
CANARY_X = b"CANARYFILEX"
CANARY_Y = b"CANARYFILEY"


@pytest.fixture()
def signed_in(client, monkeypatch):
    #: The background reader is run by hand, so a test sees exactly what it wrote.
    monkeypatch.setattr(routes_files.docreader, "read_in_background", lambda fid: None)
    token = client.post("/auth/setup", json={"password": PASSWORD}).json()["token"]
    client.headers.update({"X-Auth-Token": token})
    client.token = token
    return client


def _note(client, private: bool) -> int:
    entry = client.post("/entries", json={"content": "lab visit"}).json()
    if private:
        made = client.post(f"/entries/{entry['id']}/privacy", json={"private": True})
        assert made.json()["is_private"] is True
    return entry["id"]


def _attach(client, entry_id: int, canary: bytes, headers: dict | None = None) -> int:
    got = client.post(
        f"/entries/{entry_id}/files", files={"file": ("lab.txt", b"Lab result " + canary, "text/plain")}, headers=headers
    )
    assert got.status_code == 201, got.text
    return got.json()["attachments"][-1]["id"]


def _db_rows() -> str:
    conn = sqlite3.connect(deps.get_config().db_path)
    try:
        return "\n".join(conn.iterdump())
    finally:
        conn.close()


def _uploads_hits(canary: bytes) -> list[str]:
    folder = deps.get_config().uploads_dir
    return [p.name for p in folder.rglob("*") if p.is_file() and canary in p.read_bytes()]


def _bundle_hits(client, canary: bytes) -> list[str]:
    raw = client.post("/backups/bundle", json={}).content
    archive = zipfile.ZipFile(io.BytesIO(raw))
    return [name for name in archive.namelist() if canary in archive.read(name)]


def _assert_nowhere_in_clear(client, canary: bytes) -> None:
    assert _uploads_hits(canary) == []
    assert canary.decode() not in _db_rows()
    made = client.post("/backups")
    assert made.status_code == 201, made.text
    config = deps.get_config()
    for copy in backup.backups_dir(config.data_dir).glob("*.db"):
        assert canary not in copy.read_bytes(), copy.name
    assert _bundle_hits(client, canary) == []


def _raw_attachment(attachment_id: int) -> tuple:
    conn = sqlite3.connect(deps.get_config().db_path)
    try:
        return conn.execute(
            "SELECT ocr_text, caption, vision_ocr_text, stored_name FROM attachments WHERE id = ?", (attachment_id,)
        ).fetchone()
    finally:
        conn.close()


def test_a_file_attached_to_a_private_note_is_sealed_and_still_opens(signed_in):
    client = signed_in
    entry_id = _note(client, private=True)
    file_id = _attach(client, entry_id, CANARY_X)
    docreader.read_document_and_store(file_id)  # what the background reader would do
    _assert_nowhere_in_clear(client, CANARY_X)
    response = client.get(f"/files/{file_id}")
    assert response.content == b"Lab result " + CANARY_X
    text = client.get(f"/files/{file_id}/text")
    assert text.status_code == 200 and CANARY_X.decode() in text.json()["text"]


def test_a_note_made_private_seals_its_files_and_made_public_opens_them(signed_in):
    client = signed_in
    entry_id = _note(client, private=False)
    file_id = _attach(client, entry_id, CANARY_Y)
    docreader.read_document_and_store(file_id)
    assert CANARY_Y.decode() in (_raw_attachment(file_id)[0] or ""), "the public file was read"
    assert _uploads_hits(CANARY_Y), "a public note's file stays plain"

    client.post(f"/entries/{entry_id}/privacy", json={"private": True})
    ocr_text, *_rest, stored = _raw_attachment(file_id)
    assert crypto.is_encrypted(ocr_text)
    assert sealed_files.is_sealed(deps.get_config().uploads_dir / stored)
    _assert_nowhere_in_clear(client, CANARY_Y)
    response = client.get(f"/files/{file_id}")
    assert response.content == b"Lab result " + CANARY_Y

    client.post(f"/entries/{entry_id}/privacy", json={"private": False})
    ocr_text, *_rest, stored = _raw_attachment(file_id)
    assert CANARY_Y.decode() in ocr_text
    assert not sealed_files.is_sealed(deps.get_config().uploads_dir / stored)


def test_a_locked_vault_refuses_a_private_notes_file(signed_in):
    client = signed_in
    file_id = _attach(client, _note(client, private=True), CANARY_X)
    client.post("/auth/lock")
    token = client.post("/auth/unlock", json={"password": "wrong-password"})
    assert token.status_code != 200
    vault.close()
    #: A session with no vault key: the route refuses, and the bytes on disk are ciphertext either way.
    reply = client.get(f"/files/{file_id}")
    assert reply.status_code in (401, 409, 423)
    assert CANARY_X not in reply.content


def test_files_sealed_before_this_change_are_swept_at_unlock(signed_in):
    """Existing data: a private note's file and text written plain before
    L-general-643 are sealed by the sweep the next unlock runs."""
    from tessellate.entry import private_files

    client = signed_in
    entry_id = _note(client, private=True)
    file_id = _attach(client, entry_id, CANARY_X)
    stored = _raw_attachment(file_id)[3]
    path = deps.get_config().uploads_dir / stored
    # Put it back the way an older version left it: plain bytes, plain text.
    with vault.request_scope(client.token):
        sealed_files.unseal(path)
    conn = sqlite3.connect(deps.get_config().db_path)
    conn.execute("UPDATE attachments SET ocr_text = ? WHERE id = ?", ("Lab result " + CANARY_X.decode(), file_id))
    conn.commit()
    conn.close()
    assert _uploads_hits(CANARY_X)

    with vault.request_scope(client.token):
        assert private_files.seal_legacy() == 1
        assert private_files.seal_legacy() == 0  # idempotent
    _assert_nowhere_in_clear(client, CANARY_X)
    assert Path(path).is_file()
    response = client.get(f"/files/{file_id}/text")
    assert response.json()["text"].strip().endswith(CANARY_X.decode())


def test_the_next_unlock_seals_what_an_older_version_left_plain(signed_in):
    from tessellate.core import jobs

    client = signed_in
    file_id = _attach(client, _note(client, private=True), CANARY_Y)
    path = deps.get_config().uploads_dir / _raw_attachment(file_id)[3]
    with vault.request_scope(client.token):
        sealed_files.unseal(path)
    assert _uploads_hits(CANARY_Y)
    client.post("/auth/lock")
    client.headers.pop("X-Auth-Token")
    unlocked = client.post("/auth/unlock", json={"password": PASSWORD})
    assert unlocked.json()["vault_open"] is True
    jobs.join_threads(10.0)
    assert sealed_files.is_sealed(path)
    assert _uploads_hits(CANARY_Y) == []


def _space_with_private_note(client) -> tuple[str, int, int]:
    """An ordinary space made private around a note that was private on its own."""
    space = client.post("/spaces", json={"name": "Vault", "is_private": False}).json()["id"]
    note = client.post("/entries", json={"content": "lab visit"}, headers={"X-Workspace-ID": space}).json()["id"]
    response = client.post(f"/entries/{note}/privacy", json={"private": True})
    assert response.json()["is_private"] is True
    file_id = _attach(client, note, CANARY_X, headers={"X-Workspace-ID": space})
    got = client.post("/private-spaces/unlock", json={"secret": PASSWORD})
    assert got.status_code == 200, got.text
    response = client.put(f"/spaces/{space}/private", json={"private": True})
    assert response.status_code == 200
    from tessellate.core.database import Attachment, impersonate_workspace

    with deps.get_db().session() as session, impersonate_workspace(session, ""):
        assert session.get(Attachment, file_id).workspace_id == space  # the space owns the file row
    return space, note, file_id


def test_a_space_made_ordinary_keeps_a_note_private_on_its_own_sealed(signed_in):
    """Review of L-general-643: "Make them ordinary" unsealed every file the
    space held, a note private in its own right included."""
    client = signed_in
    space, _note_id, file_id = _space_with_private_note(client)
    off = client.put(f"/spaces/{space}/private", json={"private": False, "keep_private": False})
    assert off.status_code == 200, off.text
    _assert_nowhere_in_clear(client, CANARY_X)
    response = client.get(f"/files/{file_id}")
    assert response.content == b"Lab result " + CANARY_X


def test_a_private_space_deleted_into_an_ordinary_one_keeps_a_private_notes_file_sealed(signed_in):
    client = signed_in
    space, _note_id, file_id = _space_with_private_note(client)
    gone = client.delete(f"/spaces/{space}", params={"move_to": "default"})
    assert gone.status_code == 200, gone.text
    assert _uploads_hits(CANARY_X) == []
    response = client.get(f"/files/{file_id}")
    assert response.content == b"Lab result " + CANARY_X


def test_a_failed_commit_leaves_the_files_as_the_database_says(signed_in):
    """Review of L-general-643: the files were rewritten before the commit, so
    a rollback left a public note with a sealed file (and the other way)."""
    from sqlalchemy import event

    from tessellate.core.database import Entry
    from tessellate.entry import manager_private

    client = signed_in
    entry_id = _note(client, private=False)
    file_id = _attach(client, entry_id, CANARY_Y)
    path = deps.get_config().uploads_dir / _raw_attachment(file_id)[3]

    def refuse(_session):
        raise RuntimeError("the disk refused the commit")

    with vault.request_scope(client.token), deps.get_db().session() as session:
        entry = session.get(Entry, entry_id)
        assert manager_private.set_private(session, entry, True)
        event.listen(session, "before_commit", refuse)
        with pytest.raises(RuntimeError):
            session.commit()
        session.rollback()
        event.remove(session, "before_commit", refuse)
    assert not sealed_files.is_sealed(path), "the note is still public, so its file stays plain"
    response = client.get(f"/entries/{entry_id}")
    assert response.json()["is_private"] is False

    client.post(f"/entries/{entry_id}/privacy", json={"private": True})
    assert sealed_files.is_sealed(path)
    with vault.request_scope(client.token), deps.get_db().session() as session:
        entry = session.get(Entry, entry_id)
        assert manager_private.set_private(session, entry, False)
        event.listen(session, "before_commit", refuse)
        with pytest.raises(RuntimeError):
            session.commit()
        session.rollback()
        event.remove(session, "before_commit", refuse)
    assert sealed_files.is_sealed(path), "the note is still private, so its file stays sealed"
    assert _uploads_hits(CANARY_Y) == []


def test_the_sweep_leaves_a_note_made_public_since_alone(signed_in):
    """seal_legacy reads which notes are private as it seals, not from a list
    taken before: a note made ordinary in between is not sealed again."""
    from tessellate.entry import private_files

    client = signed_in
    entry_id = _note(client, private=True)
    file_id = _attach(client, entry_id, CANARY_Y)
    path = deps.get_config().uploads_dir / _raw_attachment(file_id)[3]
    with vault.request_scope(client.token):
        sealed_files.unseal(path)
    real = private_files._plain_rows
    calls = []

    def then_public(session):
        found = real(session)
        if not calls:
            calls.append(1)
            response = client.post(f"/entries/{entry_id}/privacy", json={"private": False})
            assert response.status_code == 200
        return found

    private_files._plain_rows = then_public
    try:
        with vault.request_scope(client.token):
            assert private_files.seal_legacy() == 0
    finally:
        private_files._plain_rows = real
    assert not sealed_files.is_sealed(path)


def test_a_file_synced_in_for_a_private_note_lands_sealed(signed_in, monkeypatch):
    """L-general-786: an arrival from the other computer for a private note was
    written plain until the next unlock's sweep."""
    import hashlib

    from tessellate.entry import sync_extras_apply

    client = signed_in
    entry_id = _note(client, private=True)
    data = b"Lab result " + CANARY_Y
    monkeypatch.setattr(sync_extras_apply.Apply, "_note_id", lambda self, sid: entry_id)
    item = {"note": "peer:1", "sha1": hashlib.sha1(data, usedforsecurity=False).hexdigest(), "filename": "lab.txt", "sid": "peer:f1"}
    with vault.request_scope(client.token), deps.get_db().session() as session:
        apply = sync_extras_apply.Apply(session, deps.get_config().data_dir, "me", "peer", None)
        assert apply.file(item, data) == "applied"
        session.commit()
    assert _uploads_hits(CANARY_Y) == []
    file_id = client.get(f"/entries/{entry_id}").json()["attachments"][-1]["id"]
    response = client.get(f"/files/{file_id}")
    assert response.content == data
