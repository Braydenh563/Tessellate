"""A full backup goes in whole or not at all, and a swapped notebook always signs everyone out.

The restore replaced the database first and unpacked the attached files over
the live ones after: a damaged file in the zip, or a full disk, left the old
notes gone, a live attachment emptied, and the old sessions (with the old data
key) still writing private notes the restored vault could never open
(audit w-security-1222, H2; SEC-07 again).
"""

from __future__ import annotations

import errno
import io
import os
import shutil
import zipfile

import pytest
from fastapi.testclient import TestClient

from tessellate.api import routes_auth
from tessellate.core import backup_bundle, backup_files, deps, sync_state
from tests.test_backup_bundle import _notes, _seed

LIVE = b"%PDF-1.4 the newer live file, longer than the one in the zip" * 3


def _damaged(good: bytes) -> bytes:
    """The same backup with one byte of an attached file changed (a worn USB stick)."""
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(good)) as source, zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as zf:
        for name in source.namelist():
            zf.writestr(name, source.read(name))
    raw = bytearray(out.getvalue())
    raw[raw.find(b"%PDF-1.4 a scanned page") + 12] ^= 1
    return bytes(raw)


def _restore(client, blob: bytes):
    return TestClient(client.app, raise_server_exceptions=False).post(
        "/backups/bundle/restore", files={"file": ("x.zip", blob)}
    )


@pytest.fixture
def ended(monkeypatch):
    calls: list[int] = []
    real = routes_auth.end_every_session
    monkeypatch.setattr(routes_auth, "end_every_session", lambda: (calls.append(1), real())[1])
    return calls


def _leftovers() -> list[str]:
    return [name for name in os.listdir(deps.get_config().data_dir) if name.startswith(".restore-files")]


def test_a_damaged_file_in_the_zip_changes_nothing(client, ended):
    _seed(client)
    good = client.get("/export/backup").content
    client.post("/entries", json={"content": "written after the backup"})
    live = deps.get_config().data_dir / "uploads" / "scan.pdf"
    live.write_bytes(LIVE)
    reply = _restore(client, _damaged(good))
    assert reply.status_code == 422 and "damaged" in reply.json()["detail"]
    assert "written after the backup" in _notes(client)
    assert live.read_bytes() == LIVE
    assert not ended and not _leftovers()


def test_a_full_disk_while_unpacking_changes_nothing(client, monkeypatch):
    _seed(client)
    good = client.get("/export/backup").content
    client.post("/entries", json={"content": "written after the backup"})

    def full(*_args):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(backup_bundle, "_stage_files", full)
    assert _restore(client, good).status_code == 507
    assert "written after the backup" in _notes(client)


@pytest.mark.parametrize("step", ["place", "reload"])
def test_once_the_notebook_is_swapped_every_session_ends_whatever_fails_next(client, ended, monkeypatch, step):
    _seed(client)
    good = client.get("/export/backup").content

    def boom(*_args, **_kwargs):
        raise RuntimeError("after the swap")

    real = deps.reload_db
    if step == "reload":
        monkeypatch.setattr(deps, "reload_db", lambda: (real(), boom())[1])
    else:
        monkeypatch.setattr(backup_files, step, boom)
    assert _restore(client, good).status_code == 500
    assert ended == [1]


def test_a_local_backup_ends_every_session_whatever_fails_next(client, ended, monkeypatch):
    _seed(client)
    name = client.post("/backups").json()["name"]
    real = deps.reload_db

    def reopened_then_failed():
        real()
        raise RuntimeError("after the swap")

    monkeypatch.setattr(deps, "reload_db", reopened_then_failed)
    raw = TestClient(client.app, raise_server_exceptions=False)
    assert raw.post("/backups/restore", json={"name": name}).status_code == 500
    assert ended == [1]


def test_a_file_that_cannot_be_put_back_is_counted_not_fatal(client):
    """A folder sits where the zip has a file: the rest still arrives and the reply says one is still waiting."""
    _seed(client)
    good = client.get("/export/backup").content
    live = deps.get_config().data_dir / "uploads" / "scan.pdf"
    live.unlink()
    (live / "in the way").mkdir(parents=True)
    reply = _restore(client, good)
    assert reply.status_code == 200, reply.text
    assert reply.json()["waiting"] >= 1 and reply.json()["signed_out"] is True


def _another_drive(monkeypatch, folder):
    """A rename into `folder` from outside it fails, as it does when the folder is a mounted volume."""
    real = os.replace

    def replace(source, target):
        inside = [os.path.realpath(p).startswith(f"{os.path.realpath(folder)}{os.sep}") for p in (source, target)]
        if inside[0] != inside[1]:
            raise OSError(errno.EXDEV, "Invalid cross-device link")
        real(source, target)

    monkeypatch.setattr(os, "replace", replace)


def test_a_folder_on_another_drive_gets_its_files_back(client, monkeypatch):
    _seed(client)
    good = client.get("/export/backup").content
    uploads = deps.get_config().data_dir / "uploads"
    was = (uploads / "scan.pdf").read_bytes()
    (uploads / "scan.pdf").write_bytes(LIVE)
    _another_drive(monkeypatch, uploads)
    reply = _restore(client, good)
    assert reply.status_code == 200, reply.text
    assert (reply.json()["skipped"], reply.json()["waiting"]) == (0, 0)
    assert (uploads / "scan.pdf").read_bytes() == was
    assert not [p.name for p in uploads.iterdir() if p.name.startswith(".")]


def test_a_full_other_drive_keeps_the_live_file_whole(client, monkeypatch):
    _seed(client)
    good = client.get("/export/backup").content
    uploads = deps.get_config().data_dir / "uploads"
    (uploads / "scan.pdf").write_bytes(LIVE)
    _another_drive(monkeypatch, uploads)

    def half(_source, target, **_kwargs):
        with open(target, "wb") as sink:
            sink.write(b"half")
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(shutil, "copyfile", half)
    reply = _restore(client, good)
    assert reply.status_code == 200 and reply.json()["waiting"] >= 1
    assert (uploads / "scan.pdf").read_bytes() == LIVE
    assert not [p.name for p in uploads.iterdir() if p.name.startswith(".")]


@pytest.mark.parametrize("step", ["end_every_session", "restored"])
def test_the_notebook_is_opened_again_whatever_the_sign_out_meets(client, monkeypatch, step):
    """A full disk while the sessions end: the swapped notebook must still be the one that is open."""
    _seed(client)
    name = client.post("/backups").json()["name"]
    opened = []
    real = deps.reload_db

    def full(*_args, **_kwargs):
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(deps, "reload_db", lambda: (opened.append(1), real())[1])
    monkeypatch.setattr(*((routes_auth, step) if step == "end_every_session" else (sync_state, step)), full)
    raw = TestClient(client.app, raise_server_exceptions=False)
    reply = raw.post("/backups/restore", json={"name": name})
    assert reply.status_code == 507
    assert opened == [1]


def test_a_full_disk_leaves_no_session_and_no_key(monkeypatch):
    """What is in memory goes before anything is written: a write that fails cannot keep someone signed in."""

    def full(*_args, **_kwargs):
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(routes_auth.reminder_token, "rotate", full)
    monkeypatch.setattr(routes_auth, "_active_tokens", {"old": 1.0})
    closed = []
    monkeypatch.setattr(routes_auth.vault, "close", lambda: closed.append(1))
    with pytest.raises(OSError):
        routes_auth.end_every_session()
    assert not routes_auth._active_tokens and closed == [1]


def test_settings_that_lie_about_their_size_are_left_out(tmp_path, monkeypatch):
    monkeypatch.setattr(backup_bundle, "MAX_PREFERENCES_BYTES", 10)
    archive = tmp_path / "a.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("preferences.json", b'{"theme": "dark"}')
    with zipfile.ZipFile(archive) as zf:
        zf.getinfo("preferences.json").file_size = 5
        assert backup_bundle._read_preferences(zf, zf.namelist()) == {}
