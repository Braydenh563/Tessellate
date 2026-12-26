"""A delete or a save that fails leaves the file it was about (audit w-security-1222, M1).

Each of these removed or cut the file first and then failed on the database or
the disk, so the row (or the note in the bin) came back with nothing behind it.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from tessellate.core import atomic_io, deps, file_drop, reading_bin, recordings, undo_bin
from tessellate.entry import manager_purge

PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360000002000154a24f5f0000000049454e44ae426082"
)
TEXT = b"original line\n" * 500


def _locked(*_args, **_kwargs):
    raise OperationalError("COMMIT", {}, Exception("database is locked"))


def _quiet(client):
    return TestClient(client.app, raise_server_exceptions=False, headers=client.headers)


@pytest.fixture
def attached(client):
    note = client.post("/entries", json={"content": "a note with a file"}).json()["id"]
    client.post(f"/entries/{note}/files", files={"file": ("plan.txt", TEXT, "text/plain")})
    return note, client.get(f"/entries/{note}").json()["attachments"][0]["id"]


@pytest.fixture
def picture(client):
    return client.post("/media/upload", files={"file": ("p.png", PNG, "image/png")}).json()


def test_a_save_that_runs_out_of_disk_keeps_the_old_text(client, attached, monkeypatch):
    _, file_id = attached

    def full(_fd):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(atomic_io.os, "fsync", full)
    assert _quiet(client).put(f"/files/{file_id}/text", json={"text": "edited"}).status_code >= 500
    monkeypatch.undo()
    assert client.get(f"/files/{file_id}/text").json()["text"].encode() == TEXT


def test_a_saved_file_keeps_its_line_endings(client, attached):
    _, file_id = attached
    sent = client.put(f"/files/{file_id}/text", json={"text": "a\r\nb\n"})
    assert sent.status_code == 200
    assert client.get(f"/files/{file_id}").content == b"a\r\nb\n"


def test_emptying_the_bin_that_fails_keeps_the_files(client, attached, monkeypatch):
    note, file_id = attached
    client.delete(f"/entries/{note}")
    real = manager_purge.log_action
    monkeypatch.setattr(
        manager_purge, "log_action", lambda s, action, *a, **k: _locked() if action == "purged" else real(s, action, *a, **k)
    )
    assert _quiet(client).post("/recycle-bin/empty").status_code >= 500
    monkeypatch.undo()
    sent = client.post(f"/entries/{note}/restore")
    assert sent.status_code == 200
    assert client.get(f"/files/{file_id}").content == TEXT
    client.delete(f"/entries/{note}")
    sent = client.post("/recycle-bin/empty")
    assert sent.status_code == 200
    assert not list(deps.get_config().uploads_dir.iterdir()), "and one that works still takes them"


def test_a_file_delete_that_fails_keeps_the_file(client, attached, monkeypatch):
    _, file_id = attached
    monkeypatch.setattr(manager_purge, "log_action", _locked)
    refused = _quiet(client).delete(f"/files/{file_id}")
    assert refused.status_code == 503
    monkeypatch.undo()
    assert client.get(f"/files/{file_id}").content == TEXT


@pytest.mark.parametrize("fails", ["the stash", "the row"])
def test_a_picture_delete_that_fails_keeps_the_picture(client, picture, monkeypatch, fails):
    if fails == "the row":
        monkeypatch.setattr(reading_bin, "forget_page_reads", _locked)
    else:
        real = Path.write_text

        def full(self, *args, **kwargs):
            if self.name == "stash.json":
                raise OSError(28, "No space left on device")
            return real(self, *args, **kwargs)

        monkeypatch.setattr(Path, "write_text", full)
    refused = _quiet(client).delete(f"/media/{picture['id']}")
    assert refused.status_code >= 500
    monkeypatch.undo()
    assert client.get(picture["url"]).content == PNG


def test_a_deleted_picture_is_gone_and_undo_brings_it_back(client, picture):
    token = client.delete(f"/media/{picture['id']}").json()["undo_token"]
    assert client.get(picture["url"]).status_code == 404
    sent = client.post("/media/restore", json={"token": token})
    assert sent.status_code == 200
    assert client.get(picture["url"]).content == PNG


def test_clearing_unused_pictures_that_fails_keeps_them(client, picture, monkeypatch):
    monkeypatch.setattr(reading_bin, "forget_page_reads", _locked)
    refused = _quiet(client).delete("/media/orphans")
    assert refused.status_code >= 500
    monkeypatch.undo()
    assert client.get(picture["url"]).content == PNG


def test_the_stash_copies_when_the_disk_cannot_link(tmp_path, monkeypatch):
    source = tmp_path / "a.bin"
    source.write_bytes(b"bytes")

    def no_links(*_args, **_kwargs):
        raise OSError("not here")

    monkeypatch.setattr(os, "link", no_links)
    token = undo_bin.stash(tmp_path, "media", {}, {"bytes": source})
    _, kept = undo_bin.take(tmp_path, "media", token)
    assert kept["bytes"].read_bytes() == b"bytes" and source.exists()


def test_a_savepoint_does_not_take_the_file_and_a_rollback_forgets_it(client, tmp_path):
    path = tmp_path / "kept.bin"
    path.write_bytes(b"x")
    session = deps.get_db().session()
    try:
        with session.begin_nested():
            file_drop.after_commit(session, path)
        assert path.exists()
        session.rollback()
        session.commit()
        assert path.exists()
        file_drop.after_commit(session, path)
        session.connection()
        session.commit()
        assert not path.exists()
    finally:
        session.close()


def test_a_recording_purge_waits_for_the_commit(client, tmp_path, monkeypatch):
    audio = tmp_path / "a.webm"
    audio.write_bytes(b"x")
    monkeypatch.setattr(recordings, "path_of", lambda _row: audio)
    session = deps.get_db().session()
    try:
        row = recordings.Recording()
        session.add(row)
        session.flush()
        recordings.purge(session, row)
        session.rollback()
        assert audio.exists()
    finally:
        session.close()
