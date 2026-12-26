"""Notes an older version saved after an upgrade are offered, not left unseen (L-general-4757).

v0.3.2 opened on a folder this version had renamed found no `memorymap.db`,
started a blank one and saved there; the next start here never looked at it.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from tessellate.core import backup, backup_records, deps, older_notebook
from tests.test_backup_inside_1222 import _bring, _inside, _note
from tests.test_upgrade_pre_brief7_db import FIXTURE

OLD = "memorymap.db"  # brand: keep


@pytest.fixture(autouse=True)
def _nothing_said():
    older_notebook._found.clear()  # noqa: SLF001
    yield
    older_notebook._found.clear()  # noqa: SLF001


def _data() -> Path:
    return Path(deps.get_config().data_dir)


def _older(data: Path, rows: bool = True) -> set[str]:
    """The notebook an older version made, its last save still in the log beside it."""
    connection = sqlite3.connect(data / OLD)
    connection.executescript(FIXTURE.read_text(encoding="utf-8"))
    if not rows:
        connection.execute("DELETE FROM entries")
        connection.execute("DELETE FROM documents")
    connection.commit()
    words = {row[0] for row in connection.execute("SELECT content FROM entries WHERE is_deleted = 0")}
    connection.close()
    return words


def test_they_become_a_backup_that_look_inside_brings_in(client):
    _note(client, "written in this version")
    words = _older(_data())
    assert words
    assert older_notebook.keep(_data())
    said = client.get("/backups/integrity").json()["stale_backup"]
    assert "you wrote in an older version" in said and "Look inside" in said
    row = next(r for r in client.get("/backups").json() if r["origin"] == "older")
    assert row["origin_words"] in said
    items = _inside(client, row["name"])["items"]
    _bring(client, row["name"], *[i for i in items if i["kind"] == "note"])
    here = {e["content"] for e in client.get("/entries?limit=100").json()}
    assert words <= here and "written in this version" in here


def test_the_file_is_kept_aside_and_offered_once(client):
    _older(_data())
    before = (_data() / OLD).read_bytes()
    assert older_notebook.keep(_data())
    assert not (_data() / OLD).exists()
    (kept,) = _data().glob(f"{OLD}.older-version-*")
    assert kept.read_bytes() == before
    assert older_notebook.keep(_data()) is False


def test_a_blank_one_is_left_as_it_is(client):
    _older(_data(), rows=False)
    assert older_notebook.keep(_data()) is False
    assert (_data() / OLD).exists() and older_notebook.said() == ""


def test_a_file_held_open_leaves_no_second_backup(client, monkeypatch):
    _older(_data())

    def held(*args, **kwargs):
        raise PermissionError("held open")

    monkeypatch.setattr(older_notebook.aside, "set_aside_database", held)
    count = len(backup.backup_files(_data()))
    with pytest.raises(PermissionError):
        older_notebook.keep(_data())
    assert (_data() / OLD).exists() and len(backup.backup_files(_data())) == count


def test_daily_backups_never_push_it_out(tmp_path):
    files = []
    for number in range(12):
        path = tmp_path / f"tessellate-{number:02}.db.gz"
        path.write_bytes(b"x")
        backup_records.write_record(path, "older" if number == 11 else "daily", checked=True)
        files.append(path)
    assert files[11] not in backup_records.past_keep(files, 3)
