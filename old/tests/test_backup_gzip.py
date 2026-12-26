"""Backups are gzip-compressed (`tessellate-<stamp>.db.gz`); every reader still
takes the older plain `.db` files already in people's folders (L-general-1562)."""

from __future__ import annotations

import gzip
import sqlite3
from datetime import datetime, timezone

import pytest

from tessellate.core import backup, backup_read, deps, selfcheck
from tests._clock import pin_clock

FIXED = datetime(2026, 12, 21, 3, 0, 0, tzinfo=timezone.utc)


def _save(client, content):
    made = client.post("/entries", json={"content": content})
    assert made.status_code == 201


def _plain_backup(config, stamp="20200101-000000"):
    """A backup as the app wrote them before compression."""
    path = backup.backups_dir(config.data_dir) / f"tessellate-{stamp}.db"
    backup.snapshot(config.db_path, path)
    return path


def test_a_new_backup_is_gzip_and_smaller_than_the_plain_copy(client, monkeypatch):
    pin_clock(monkeypatch, FIXED)
    for i in range(40):
        _save(client, f"garden dentist budget recipe note {i} " * 20)
    config = deps.get_config()
    path = backup.backup_now(config.db_path, config.data_dir, origin="manual")
    assert path.name == "tessellate-20261221-030000.db.gz"
    assert path.read_bytes()[:2] == b"\x1f\x8b"
    plain = _plain_backup(config)
    assert path.stat().st_size < plain.stat().st_size
    names = sorted(p.name for p in backup.backups_dir(config.data_dir).iterdir())
    assert not [n for n in names if n.endswith(".partial")]
    assert any(n == path.name + ".json" for n in names)


def test_restore_of_a_compressed_backup_brings_back_the_notes(client):
    config = deps.get_config()
    _save(client, "needle in the compressed backup")
    path = backup.backup_now(config.db_path, config.data_dir, origin="manual")
    assert path.suffix == ".gz"
    counts = backup_read.notebook_counts(path)
    assert counts and counts["notes"] >= 1
    with sqlite3.connect(config.db_path) as conn:
        conn.execute("DELETE FROM entries")
    backup.restore_backup(path.name, config.db_path, config.data_dir)
    with sqlite3.connect(config.db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM entries WHERE content LIKE '%needle%'").fetchone()[0] == 1


def test_restore_of_an_old_uncompressed_backup_still_works(client):
    config = deps.get_config()
    _save(client, "needle in the old backup")
    old = _plain_backup(config)
    assert old.read_bytes()[:6] == b"SQLite"
    assert [b["name"] for b in backup.list_backups(config.data_dir) if b["name"] == old.name]
    assert backup_read.notebook_counts(old)["notes"] >= 1
    backup.verify_copy(old)
    with sqlite3.connect(config.db_path) as conn:
        conn.execute("DELETE FROM entries")
    backup.restore_backup(old.name, config.db_path, config.data_dir)
    with sqlite3.connect(config.db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM entries WHERE content LIKE '%needle%'").fetchone()[0] == 1


def test_old_and_new_backups_list_together_newest_first_and_prune_together(client, monkeypatch):
    pin_clock(monkeypatch, FIXED)
    config = deps.get_config()
    _plain_backup(config, "20200101-000000")
    _plain_backup(config, "20200102-000000")
    new = backup.backup_now(config.db_path, config.data_dir, keep=2, origin="manual")
    names = [b["name"] for b in backup.list_backups(config.data_dir)]
    assert names[0] == new.name
    assert len(names) == 2 and names[1] == "tessellate-20200102-000000.db"


def test_a_damaged_compressed_backup_is_refused_and_leaves_the_notebook(client):
    config = deps.get_config()
    path = backup.backup_now(config.db_path, config.data_dir, origin="manual")
    before = config.db_path.read_bytes()
    data = bytearray(path.read_bytes())
    for i in range(len(data) // 3, len(data) // 3 + 64):
        data[i] ^= 0xFF
    path.write_bytes(bytes(data))
    with pytest.raises(OSError):
        backup.verify_copy(path)
    assert backup_read.notebook_counts(path) is None
    with pytest.raises(ValueError, match="damaged"):
        backup.restore_backup(path.name, config.db_path, config.data_dir)
    assert config.db_path.read_bytes() == before
    assert not config.db_path.with_name(f"{config.db_path.name}.restore-tmp").exists()


def test_a_gzip_of_something_that_is_not_a_notebook_is_refused(client):
    config = deps.get_config()
    bogus = backup.backups_dir(config.data_dir) / "tessellate-20200101-000000.db.gz"
    bogus.write_bytes(gzip.compress(b"not a database at all" * 100))
    with pytest.raises(ValueError):
        backup.restore_backup(bogus.name, config.db_path, config.data_dir)


def test_same_second_compressed_backups_do_not_overwrite_each_other(client, monkeypatch):
    pin_clock(monkeypatch, FIXED)
    config = deps.get_config()
    first = backup.backup_now(config.db_path, config.data_dir, origin="manual")
    second = backup.backup_now(config.db_path, config.data_dir, origin="manual")
    assert first != second and second.name.endswith("-1.db.gz")
    assert [b["name"] for b in backup.list_backups(config.data_dir)][:2] == [second.name, first.name]


def test_delete_and_download_names_work_for_a_compressed_backup(client):
    config = deps.get_config()
    path = backup.backup_now(config.db_path, config.data_dir, origin="manual")
    listed = {b["name"] for b in client.get("/backups").json()}
    assert path.name in listed
    summary = client.get(f"/backups/summary?name={path.name}")
    assert summary.json()["backup"]["notes"] >= 0
    deleted = client.delete(f"/backups/{path.name}")
    assert deleted.status_code == 200
    assert not path.exists() and not (path.parent / f"{path.name}.json").exists()


def test_the_boot_offer_reads_a_compressed_backup(client):
    config = deps.get_config()
    _save(client, "offered")
    path = backup.backup_now(config.db_path, config.data_dir, origin="manual")
    selfcheck.forget_offers() if hasattr(selfcheck, "forget_offers") else None
    offer = selfcheck.restore_offer(config.db_path, config.data_dir, has_user=False)
    assert offer and offer["name"] == path.name and offer["notes"] >= 1
