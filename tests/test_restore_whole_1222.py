"""A full backup comes back whole or not at all (w-soak-1222, L-general-3307).

One damaged byte in one attached file used to leave the notebook replaced, a
live attachment cut to nothing and the rest not restored, with a bare error.
"""

from __future__ import annotations

import io
import json
import os
import sqlite3
import zipfile

import pytest

from tessellate.core import backup_bundle, backup_files


def _folder(root, rows: int, body: bytes):
    (root / "uploads").mkdir(parents=True)
    with sqlite3.connect(root / "tessellate.db") as db:
        db.execute("CREATE TABLE users (id)")
        db.execute("CREATE TABLE entries (id, content)")
        db.executemany("INSERT INTO entries VALUES (?, ?)", [(n, f"line {n}") for n in range(rows)])
    db.close()
    for n in range(3):
        (root / "uploads" / f"f{n}.txt").write_bytes(body + bytes([65 + n]) * 3000)
    return root


def _state(root):
    with sqlite3.connect(root / "tessellate.db") as db:
        rows = db.execute("SELECT count(*) FROM entries").fetchone()[0]
    db.close()
    return rows, [p.read_bytes()[:4] for p in sorted((root / "uploads").iterdir())]


@pytest.fixture()
def pair(tmp_path):
    saved, live = _folder(tmp_path / "saved", 3, b"save"), _folder(tmp_path / "live", 9, b"live")
    archive = tmp_path / "b.zip"
    backup_bundle.build_zip(saved, saved / "tessellate.db", archive)
    return archive, live


def _left(live):
    return list(live.glob(f"{backup_files.STAGING_PREFIX}*"))


def _restore(archive, live):
    return backup_bundle.restore_zip(archive, live / "tessellate.db", live, 5)


def _damage(archive, member="uploads/f1.txt"):
    with zipfile.ZipFile(archive) as opened:
        offset = opened.getinfo(member).header_offset
    raw = bytearray(archive.read_bytes())
    raw[offset + 30 + len(member) + 4] ^= 0xFF
    archive.write_bytes(raw)


def test_a_damaged_file_in_the_zip_changes_nothing_and_is_said(pair):
    archive, live = pair
    before = _state(live)
    _damage(archive)
    with pytest.raises(backup_bundle.BundleError, match="damaged"):
        _restore(archive, live)
    assert _state(live) == before
    assert not _left(live)


def test_a_whole_zip_comes_back_and_nothing_is_left_beside_it(pair):
    archive, live = pair
    assert _restore(archive, live)["files"] == 3
    assert _state(live) == (3, [b"save"] * 3)
    assert not _left(live)


def test_a_kill_before_the_swap_keeps_the_live_notebook(pair, monkeypatch):
    archive, live = pair
    before = _state(live)
    monkeypatch.setattr("tessellate.core.backup.os.replace", _killed_at("restore-tmp"))
    with pytest.raises(KeyboardInterrupt):
        _restore(archive, live)
    backup_files.finish_interrupted(live, live / "tessellate.db")
    assert _state(live) == before
    assert not _left(live)


def test_a_kill_after_the_swap_is_finished_at_the_next_start(pair, monkeypatch):
    archive, live = pair
    monkeypatch.setattr(backup_files, "move_in", _raise_kill)
    with pytest.raises(KeyboardInterrupt):
        _restore(archive, live)
    monkeypatch.undo()
    assert _state(live) == (3, [b"live"] * 3), "the swap happened, the files did not"
    assert backup_files.finish_interrupted(live, live / "tessellate.db")
    assert _state(live) == (3, [b"save"] * 3)
    assert not _left(live)


def test_a_file_another_program_holds_is_put_in_place_at_the_next_start(pair, monkeypatch):
    """Windows refuses a rename over an open file. The notebook is already the
    restored one, so the other files follow it and this one waits its turn."""
    archive, live = pair
    real = backup_files.move_in

    def held(staged, target):
        if target.name == "f1.txt":
            raise PermissionError(13, "in use")
        real(staged, target)

    monkeypatch.setattr(backup_files, "move_in", held)
    assert _restore(archive, live)["waiting"] == 1
    monkeypatch.undo()
    assert _state(live) == (3, [b"save", b"live", b"save"])
    assert backup_files.finish_interrupted(live, live / "tessellate.db")
    assert _state(live) == (3, [b"save"] * 3)


def _raise_kill(*_args):
    raise KeyboardInterrupt


def _killed_at(part):
    import os

    real = os.replace

    def replace(source, target):
        if part in str(source):
            raise KeyboardInterrupt
        return real(source, target)

    return replace


def test_a_cut_download_is_refused_in_words(client):
    client.post("/entries", json={"content": "here before"})
    whole = client.get("/export/backup").content
    for part in (whole[: len(whole) // 2], whole[:-30], b""):
        reply = client.post("/backups/bundle/restore", files={"file": ("b.zip", part)})
        assert reply.status_code == 422, reply.text
        assert "not a Tessellate backup" in reply.json()["detail"]
    assert [e["content"] for e in client.get("/entries").json()] == ["here before"]


def test_damage_through_the_route_is_a_sentence_not_an_error(client):
    entry = client.post("/entries", json={"content": "here before"}).json()["id"]
    client.post(f"/entries/{entry}/files", files={"file": ("a.txt", b"words " * 900, "text/plain")})
    raw = client.get("/export/backup").content
    with zipfile.ZipFile(io.BytesIO(raw)) as opened:
        member = next(n for n in opened.namelist() if n.startswith("uploads/"))
        offset = opened.getinfo(member).header_offset
    broken = bytearray(raw)
    broken[offset + 30 + len(member) + 4] ^= 0xFF
    reply = client.post("/backups/bundle/restore", files={"file": ("b.zip", bytes(broken))})
    assert reply.status_code == 422, json.dumps(reply.json())
    assert "not been touched" in reply.json()["detail"]


def test_a_restore_does_not_drop_the_log_of_a_notebook_it_could_not_write_in(pair, monkeypatch):
    """A checkpoint another connection holds up answers "busy" and raises
    nothing; the log it left was then deleted with the only copy of the latest
    words, and a kill before the rename left the notebook without them."""
    archive, live = pair
    db_path = live / "tessellate.db"
    writer = sqlite3.connect(db_path)
    writer.execute("PRAGMA journal_mode=WAL")
    reader = sqlite3.connect(db_path)
    reader.execute("BEGIN")
    reader.execute("SELECT count(*) FROM entries").fetchone()
    with writer:
        writer.execute("INSERT INTO entries VALUES (99, 'written since the last checkpoint')")
    at_kill = live.parent / "at-kill.db"

    def killed(source, target):
        if str(source).endswith("restore-tmp"):
            at_kill.write_bytes(db_path.read_bytes())  # what a start would find with the log gone
            wal = db_path.with_name(db_path.name + "-wal")
            if wal.exists():
                at_kill.with_name(at_kill.name + "-wal").write_bytes(wal.read_bytes())
            raise KeyboardInterrupt
        return real(source, target)

    real = os.replace
    monkeypatch.setattr("tessellate.core.backup.os.replace", killed)
    try:
        with pytest.raises((ValueError, KeyboardInterrupt)):
            _restore(archive, live)
    finally:
        reader.close()
        writer.close()
    monkeypatch.undo()
    found = at_kill if at_kill.exists() else db_path
    with sqlite3.connect(found) as db:
        assert db.execute("SELECT count(*) FROM entries").fetchone()[0] == 10
    db.close()
