"""A purged space leaves no file behind (L-world-class-938).

Measured by the extras audit: deleting a space with its contents answered 200
and the recording was gone from every list, yet its audio stayed on disk with
nothing pointing at it, because the purge listed only attachments and uploads.
"""
from __future__ import annotations

import io
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tessellate.core import deps, selfcheck
from tessellate.core.database import workspace_scoped_models
from tessellate.repo import spaces as space_repo

WAV = b"RIFF\x24\x00\x00\x00WAVEfmt " + b"\x00" * 64
FIXED = datetime(2026, 12, 12, 9, 0, 0, tzinfo=timezone.utc)


def _files(folder: Path) -> set[str]:
    return {p.name for p in folder.iterdir()} if folder.is_dir() else set()


def _recording(client, h: dict) -> int:
    rid = client.post("/recordings", json={"title": "Private take", "mime": "audio/wav"}, headers=h).json()["id"]
    got = client.post(f"/recordings/{rid}/chunk", files={"file": ("t.wav", WAV, "audio/wav")}, data={"at": "0"}, headers=h)
    assert got.status_code == 200, got.text
    client.post(f"/recordings/{rid}/finish", json={"duration_ms": 1000}, headers=h)
    return rid


def test_purging_a_space_removes_every_file_it_held(client):
    space = client.post("/spaces", json={"name": "Audit purge"}).json()["id"]
    h = {"X-Workspace-ID": space}
    data = Path(deps.get_config().data_dir)
    before = _files(data / "recordings")
    _recording(client, h)
    binned = _recording(client, h)
    gone = client.delete(f"/recordings/{binned}", headers=h)
    assert gone.status_code in (200, 204)
    note = client.post("/entries", json={"content": "doomed"}, headers=h).json()
    client.post(f"/entries/{note['id']}/files", files={"file": ("a.txt", io.BytesIO(b"x"), "text/plain")}, headers=h)
    thumbs = data / "board-thumbs"
    thumbs.mkdir(exist_ok=True)
    (thumbs / f"{note['id']}-abc.png").write_bytes(b"png")
    assert len(_files(data / "recordings") - before) == 2

    purged = client.delete(f"/spaces/{space}?purge=1")
    assert purged.status_code == 200

    assert _files(data / "recordings") == before, "a purged space's recording audio stayed on disk"
    assert not _files(Path(deps.get_config().uploads_dir)), "an attachment stayed on disk"
    assert not _files(thumbs), "a board thumbnail stayed on disk"


def test_every_scoped_kind_with_a_file_is_in_the_registry(client):
    kinds = set(space_repo.file_kinds(deps.get_config()))
    for model in workspace_scoped_models():
        names = {c.name for c in model.__table__.columns}
        if names & {"stored_name", "filename"}:
            assert model in kinds, f"{model.__name__} keeps a file but a space purge would not remove it"


def test_check_and_repair_removes_old_stray_recording_audio(client, monkeypatch):
    monkeypatch.setattr(selfcheck, "_now", lambda: FIXED)
    folder = Path(deps.get_config().data_dir) / "recordings"
    kept = _recording(client, {})
    with deps.get_db().engine.begin() as db:  # a notebook older than the stray: one from before it is only reported
        db.exec_driver_sql("UPDATE recordings SET created_at = ?", ((FIXED - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S.%f"),))
        db.exec_driver_sql("UPDATE entries SET created_at = ?", ((FIXED - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S.%f"),))
    owned = _files(folder)
    folder.mkdir(exist_ok=True)
    old, young = folder / ("a" * 32 + ".wav"), folder / ("b" * 32 + ".wav")
    for path in (old, young):
        path.write_bytes(WAV)
    stamp = FIXED.timestamp()
    os.utime(old, (stamp - 7200, stamp - 7200))
    os.utime(young, (stamp - 60, stamp - 60))
    for name in owned:
        os.utime(folder / name, (stamp - 7200, stamp - 7200))

    report = client.post("/debug/health/self-check").json()

    assert not old.exists(), "a stray recording file survived Check and repair"
    assert young.exists(), "a file younger than an hour may be a recording still being made"
    assert owned <= _files(folder), "a file a recording names must never be removed"
    assert any("1 recording file" in line for line in report["repaired"])
    still = client.get(f"/recordings/{kept}")
    assert still.status_code == 200
