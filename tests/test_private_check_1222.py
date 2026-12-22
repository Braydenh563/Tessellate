"""Settings, Privacy and security, "Check my private notes": one press says every private note is sealed, or names what is not.

Every fault here is written straight into the stored value, because the check exists to catch what the app's own readers hide.
"""

from __future__ import annotations

import sqlite3

import pytest

from tessellate.core import deps, vault

PASSWORD = "first-pass"
LONG = "The locksmith keeps a spare behind the third brick. " * 6


@pytest.fixture()
def signed_in(client):
    token = client.post("/auth/setup", json={"password": PASSWORD}).json()["token"]
    client.headers.update({"X-Auth-Token": token})
    return client


def _private(client, words: str) -> int:
    note = client.post("/entries", json={"content": words, "tags": ["errand"]}).json()
    made = client.post(f"/entries/{note['id']}/privacy", json={"private": True}).json()
    assert made["is_private"] is True
    return note["id"]


def _store(sql: str, *values) -> None:
    db = sqlite3.connect(deps.get_config().db_path)
    try:
        db.execute(sql, values)
        db.commit()
    finally:
        db.close()


def _check(client) -> dict:
    got = client.get("/privacy/private-check")
    assert got.status_code == 200, got.text
    return got.json()


def test_nothing_private_is_said_as_nothing_and_not_as_sealed(signed_in):
    signed_in.post("/entries", json={"content": "An ordinary note"})
    got = _check(signed_in)
    assert (got["notes"], got["documents"], got["files"], got["unsealed_count"], got["backups"]) == (0, 0, 0, 0, [])


def test_a_sealed_note_with_history_a_tag_and_a_file_passes(signed_in):
    note = _private(signed_in, LONG)
    signed_in.put(f"/entries/{note}", json={"content": LONG + " Edited."})
    signed_in.post(f"/entries/{note}/files", files={"file": ("lab.txt", b"plain bytes", "text/plain")})
    got = _check(signed_in)
    assert (got["notes"], got["files"], got["unsealed_count"], got["unsealed"]) == (1, 1, 0, [])


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE entries SET content = 'The spare key is behind the brick' WHERE id = ?",
        """UPDATE entries SET tags = '["errand"]' WHERE id = ?""",
        "INSERT INTO entry_revisions (entry_id, content, tags, created_at) VALUES (?, 'an older plain copy', '[]', '2026-01-01 00:00:00')",
    ],
    ids=["words", "tag", "earlier version"],
)
def test_a_readable_value_names_its_note(signed_in, sql):
    note = _private(signed_in, "The spare key is behind the brick")
    _private(signed_in, "Another one, sealed")
    _store(sql, note)
    got = _check(signed_in)
    assert (got["notes"], got["unsealed_count"]) == (2, 1)
    assert [(row["kind"], row["id"]) for row in got["unsealed"]] == [("note", note)]
    assert got["unsealed"][0]["label"] == "The spare key is behind the brick"


def test_a_plain_file_names_its_note(signed_in):
    note = _private(signed_in, "Lab visit")
    signed_in.post(f"/entries/{note}/files", files={"file": ("lab.txt", b"plain bytes", "text/plain")})
    for path in (deps.get_config().data_dir / "uploads").rglob("*"):
        if path.is_file():
            path.write_bytes(b"plain bytes")
    got = _check(signed_in)
    assert [row["id"] for row in got["unsealed"]] == [note]


def test_locked_it_counts_and_gives_away_no_words(signed_in):
    note = _private(signed_in, "The spare key is behind the brick")
    _store("UPDATE entries SET content = 'The spare key is behind the brick' WHERE id = ?", note)
    vault.close()
    got = _check(signed_in)
    assert got["unsealed_count"] == 1
    assert "brick" not in str(got)


def test_a_backup_made_before_the_note_was_private_is_named(signed_in):
    note = signed_in.post("/entries", json={"content": LONG}).json()["id"]
    made = signed_in.post("/backups").json()["name"]
    signed_in.post(f"/entries/{note}/privacy", json={"private": True})
    later = signed_in.post("/backups").json()["name"]
    got = _check(signed_in)
    assert made in got["backups"] and later not in got["backups"]
    assert got["unsealed_count"] == 0


def test_sealing_the_named_note_again_clears_it(signed_in):
    """What "Seal them now" does with a named note: the same privacy switch, which seals what it finds readable."""
    note = _private(signed_in, "The spare key is behind the brick")
    _store("UPDATE entries SET content = 'The spare key is behind the brick', tags = '[\"errand\"]' WHERE id = ?", note)
    assert signed_in.post(f"/entries/{note}/privacy", json={"private": True}).status_code == 200
    assert _check(signed_in)["unsealed_count"] == 0
