"""Statistics says what it leaves out; About health counts the whole database
(audit 1029 X13, X17, rank 51)."""

from __future__ import annotations

from tessellate.api import routes_debug
from tessellate.core.database import Entry



def _notes(client, session):
    ids = {}
    for key, text in (("normal", "a normal note"), ("archived", "an archived note"), ("private", "a private note")):
        ids[key] = client.post("/entries", json={"content": text}).json()["id"]
    client.post(f"/entries/{ids['archived']}/archive")
    session.get(Entry, ids["private"]).is_private = True
    session.commit()


def test_the_page_says_how_many_archived_notes_it_leaves_out_and_nothing_of_a_private_one(client, session):
    """It named the private ones too, as "1 private note"; a count of them is not said now (owner, 2026-12-22)."""
    _notes(client, session)
    page = client.get("/statistics?period=all").json()
    assert page["headline"][0]["value"] == 1 and page["archived"] == 1
    assert "private" not in str(page)


def test_db_footprint_is_the_main_file_plus_its_wal_and_shm(tmp_path):
    db = tmp_path / "x.db"
    db.write_bytes(b"m" * 4096)
    (tmp_path / "x.db-wal").write_bytes(b"w" * 3000)
    (tmp_path / "x.db-shm").write_bytes(b"s" * 500)
    assert routes_debug.db_footprint(db) == {"main_bytes": 4096, "wal_bytes": 3500, "size_bytes": 7596}
    assert routes_debug.db_footprint(tmp_path / "missing.db")["size_bytes"] == 0


def test_health_reports_the_footprint_it_sums(client):
    client.post("/entries", json={"content": "make the file"})
    db = client.get("/debug/health").json()["db"]
    assert db["size_bytes"] == db["main_bytes"] + db["wal_bytes"] > 0
