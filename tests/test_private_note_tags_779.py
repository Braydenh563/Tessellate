"""L-general-779: a private note's tags are sealed like its text.

Tags sat in clear in `entries.tags`, the search index (`entries_fts` and its
vocabulary), `entry_revisions.tags`, the audit log's before/after payloads and
so every backup. Each test plants a canary tag and scans every row of the
database and the backup copy for it, locked and unlocked.
"""

from __future__ import annotations

import sqlite3

import pytest

from tessellate.core import crypto, deps, vault

PASSWORD = "first-pass"
#: A plain word that must never reach the disk in clear: a canary, not a credential.
CANARY = "zebraquartztag"


@pytest.fixture()
def signed_in(client):
    token = client.post("/auth/setup", json={"password": PASSWORD}).json()["token"]
    client.headers.update({"X-Auth-Token": token})
    client.token = token
    return client


def _note(client, tags=(CANARY,), private=False) -> int:
    made = client.post("/entries", json={"content": "a visit to the vet on friday", "tags": list(tags)})
    assert made.status_code in (200, 201), made.text
    entry_id = made.json()["id"]
    if private:
        _privacy(client, entry_id, True)
    return entry_id


def _privacy(client, entry_id: int, private: bool) -> None:
    made = client.post(f"/entries/{entry_id}/privacy", json={"private": private})
    assert made.status_code == 200, made.text


def _retag(client, entry_id: int, tags) -> None:
    edited = client.put(f"/entries/{entry_id}", json={"tags": list(tags)})
    assert edited.status_code == 200, edited.text


def _dump() -> str:
    conn = sqlite3.connect(deps.get_config().db_path)
    try:
        return "\n".join(conn.iterdump())
    finally:
        conn.close()


def _backup_hits(client) -> list[str]:
    made = client.post("/backups")
    assert made.status_code == 201, made.text
    folder = deps.get_config().data_dir / "backups"
    return [p.name for p in folder.rglob("*") if p.is_file() and CANARY.encode() in p.read_bytes()]


def _raw_tags(entry_id: int) -> str:
    conn = sqlite3.connect(deps.get_config().db_path)
    try:
        return conn.execute("SELECT tags FROM entries WHERE id = ?", (entry_id,)).fetchone()[0]
    finally:
        conn.close()


def _lock() -> None:
    vault.close()  # the vault only: the app stays open, a private note reads as locked


def _unlock(client) -> None:
    opened = client.post("/auth/unlock-vault", json={"password": PASSWORD})
    assert opened.status_code == 200, opened.text


def _assert_sealed_everywhere(client) -> None:
    assert CANARY not in _dump()  # entries, search index and vocabulary, revisions, audit payloads
    assert _backup_hits(client) == []


def test_a_note_made_private_seals_its_tags_in_all_five_places(signed_in):
    client = signed_in
    entry_id = _note(client)
    _retag(client, entry_id, [CANARY, CANARY + "two"])  # a revision and an audit before/after, in clear
    assert CANARY in _dump()
    _privacy(client, entry_id, True)
    _assert_sealed_everywhere(client)
    assert crypto.is_encrypted(_raw_tags(entry_id))


def test_unlocked_a_private_notes_tags_still_read_everywhere(signed_in):
    client = signed_in
    entry_id = _note(client)
    _retag(client, entry_id, [CANARY, CANARY + "two"])
    _privacy(client, entry_id, True)
    assert client.get(f"/entries/{entry_id}").json()["tags"] == [CANARY, CANARY + "two"]
    assert CANARY in client.get("/tags").json()
    shown = client.get(f"/entries/{entry_id}/history")
    assert shown.status_code == 200, shown.text
    assert CANARY in shown.text


def test_locked_a_private_notes_tags_show_nowhere_and_come_back_at_unlock(signed_in):
    client = signed_in
    entry_id = _note(client, private=True)
    _lock()
    assert CANARY not in client.get("/tags").text
    assert CANARY not in client.get(f"/entries/{entry_id}").text
    assert CANARY not in client.get(f"/entries/{entry_id}/history").text
    _assert_sealed_everywhere(client)
    _unlock(client)
    assert client.get(f"/entries/{entry_id}").json()["tags"] == [CANARY]


def test_tags_edited_on_a_private_note_land_sealed(signed_in):
    client = signed_in
    entry_id = _note(client, tags=(), private=True)
    _retag(client, entry_id, [CANARY])
    _retag(client, entry_id, [CANARY, "other"])
    _assert_sealed_everywhere(client)
    assert client.get(f"/entries/{entry_id}").json()["tags"] == [CANARY, "other"]


def test_a_tag_edit_on_a_private_note_can_be_undone_from_its_history(signed_in):
    client = signed_in
    entry_id = _note(client, tags=("first",), private=True)
    _retag(client, entry_id, [CANARY])
    items = client.get(f"/entries/{entry_id}/history").json()["items"]
    edited = [e for e in items if e.get("action") == "edited"]
    assert edited, items
    restored = client.post(f"/entries/{entry_id}/restore/{edited[0]['id']}")
    assert restored.status_code == 200, restored.text
    assert client.get(f"/entries/{entry_id}").json()["tags"] == [CANARY]
    _assert_sealed_everywhere(client)


def test_a_note_made_ordinary_again_gets_its_tags_back_in_the_plain(signed_in):
    client = signed_in
    entry_id = _note(client, private=True)
    _privacy(client, entry_id, False)
    assert _raw_tags(entry_id) == f'["{CANARY}"]'
    assert client.get(f"/entries/{entry_id}").json()["tags"] == [CANARY]


def test_tags_an_older_version_left_plain_are_swept_at_unlock(signed_in):
    from tessellate.entry import private_tags

    client = signed_in
    entry_id = _note(client, private=True)
    conn = sqlite3.connect(deps.get_config().db_path)
    conn.execute("UPDATE entries SET tags = ? WHERE id = ?", (f'["{CANARY}"]', entry_id))
    conn.execute("UPDATE entry_revisions SET tags = ? WHERE entry_id = ?", (f'["{CANARY}"]', entry_id))
    conn.commit()
    conn.close()
    assert CANARY in _dump()
    with vault.request_scope(client.token):
        assert private_tags.seal_legacy() >= 1
        assert private_tags.seal_legacy() == 0  # idempotent
    assert CANARY not in _dump()
    assert client.get(f"/entries/{entry_id}").json()["tags"] == [CANARY]


def test_a_long_past_version_left_plain_is_swept_with_the_rest(signed_in):
    """A long revision is kept packed, so the sweep met bytes, threw, and sealed nothing at all at any unlock."""
    from tessellate.core.database_base import PackedText
    from tessellate.entry import private_tags

    client = signed_in
    entry_id = _note(client, private=True)
    long = f"{CANARY} " + "a long line of the note as it was, " * 20
    sealed_already = "a second line, kept sealed, " * 20
    pack = PackedText().process_bind_param
    conn = sqlite3.connect(deps.get_config().db_path)
    conn.execute("UPDATE entries SET tags = ? WHERE id = ?", (f'["{CANARY}"]', entry_id))
    made = "INSERT INTO entry_revisions (entry_id, content, tags, created_at) VALUES (?, ?, '[]', '2026-01-01 00:00:00')"
    conn.execute(made, (entry_id, pack(long, None)))
    with vault.request_scope(client.token):
        conn.execute(made, (entry_id, pack(crypto.encrypt(vault.key(), sealed_already), None)))
    conn.commit()
    conn.close()
    with vault.request_scope(client.token):
        assert private_tags.seal_legacy() >= 2
        assert private_tags.seal_legacy() == 0
        conn = sqlite3.connect(deps.get_config().db_path)
        kept = [PackedText().process_result_value(row[0], None) for row in conn.execute(
            "SELECT content FROM entry_revisions WHERE entry_id = ?", (entry_id,))]
        conn.close()
        assert all(c.startswith(crypto.PREFIX) for c in kept if c), kept
        assert {long, sealed_already} <= {crypto.decrypt(vault.key(), c) for c in kept if c}
    assert CANARY not in _dump()


def test_tags_open_after_a_vault_key_rotation(signed_in):
    client = signed_in
    entry_id = _note(client, private=True)
    _retag(client, entry_id, [CANARY, "x"])
    rotated = client.post("/auth/rotate-vault-key", json={"current_password": PASSWORD})
    assert rotated.status_code == 200, rotated.text
    client.headers.update({"X-Auth-Token": rotated.json()["token"]})
    assert client.get(f"/entries/{entry_id}").json()["tags"] == [CANARY, "x"]
    assert CANARY in client.get(f"/entries/{entry_id}/history").text
    _assert_sealed_everywhere(client)


def test_the_encryption_topic_says_tags_are_sealed_now():
    """Replaces the L-general-121 test, which pinned the help saying tags were plain."""
    from tessellate.ai.help_chat import HELP_TOPICS

    body = next(t for t in HELP_TOPICS if t["id"] == "encryption")["body"]
    assert "Their tags are sealed the same way" in body
    assert "tags show in the tag list" not in body


def _query_ids(client, query: str) -> list[int]:
    body = client.get("/entries/query", params={"q": query}).json()
    return [row["id"] for row in body.get("rows") or body.get("entries") or body.get("notes") or []]


def test_unlocked_a_private_note_is_still_found_by_its_tag_l_general_1567(signed_in):
    client = signed_in
    entry_id = _note(client, private=True)
    assert entry_id in _query_ids(client, f"tag:{CANARY}")
    assert entry_id in [row["id"] for row in client.get("/entries").json() if CANARY in row["tags"]]
    _lock()
    assert entry_id not in _query_ids(client, f"tag:{CANARY}")
