"""A backup from a later release that keeps the words elsewhere never takes the notebook's place (L-general-6552)."""

from __future__ import annotations

import shutil
import sqlite3

import pytest

from tessellate.core import backup, deps


def _from_later(path, change):
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE IF NOT EXISTS alembic_version (version_num TEXT)")
        db.execute("DELETE FROM alembic_version")
        db.execute("INSERT INTO alembic_version VALUES ('from-the-future')")
        db.execute("DROP VIEW search_rows")
        for (name,) in db.execute("SELECT name FROM sqlite_master WHERE type = 'trigger'").fetchall():
            db.execute(f'DROP TRIGGER "{name}"')
        db.execute(change)
    db.close()


def _backup(client, change):
    """A note, a backup of it made to look a later release's, and its name."""
    client.post("/entries", json={"content": "The heron came back"})
    config = deps.get_config()
    made = backup.backup_now(config.db_path, config.data_dir, 5)
    plain = made.with_name("notebook.db")
    with backup.readable(made) as source:
        shutil.copyfile(source, plain)
    _from_later(plain, change)
    made.unlink()
    if made.suffix == ".gz":
        backup.compress_file(plain, made)
        plain.unlink(missing_ok=True)
    else:
        plain.rename(made)
    return made.name


@pytest.mark.parametrize("change", ("ALTER TABLE entries RENAME COLUMN content TO body",))
def test_it_is_refused_before_the_swap_and_when_looked_into(client, change):
    name = _backup(client, change)
    answer = client.post("/backups/restore", json={"name": name})
    assert (answer.status_code, answer.json()["detail"]) == (422, backup.NEWER_BACKUP)
    looked = client.get("/backups/inside", params={"name": name})
    assert (looked.status_code, looked.json()["detail"]) == (422, backup.NEWER_BACKUP)
    notes = client.get("/entries").json()
    assert "The heron came back" in str(notes)


def test_one_with_only_an_added_column_is_restored(client):
    name = _backup(client, "ALTER TABLE entries ADD COLUMN mood TEXT")
    answer = client.post("/backups/restore", json={"name": name})
    assert answer.status_code == 200
