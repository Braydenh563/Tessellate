"""L-general-4745: one note taken back from a backup, without replacing the notebook."""

from __future__ import annotations

import sqlite3

import pytest

from tessellate.core import backup, deps


@pytest.fixture
def kept(client):
    """A backup holding three notes: one changed since, one deleted since, one as it was."""
    ids = {}
    for key, text in {
        "spoiled": "# Bread\n\nFlour 500 g and water 350 g.",
        "gone": "# Tyre pressures\n\nFront 32, back 35. #car",
        "same": "# Library card\n\nNumber 20417.",
    }.items():
        ids[key] = client.post("/entries", json={"content": text, "category": "Home", "tags": ["kept"]}).json()["id"]
    name = client.post("/backups").json()["name"]
    client.put(f"/entries/{ids['spoiled']}", json={"content": "# Bread\n\nxx"})
    client.delete(f"/entries/{ids['gone']}")
    client.delete(f"/entries/{ids['gone']}/permanent")
    return name, ids


def _look(client, name, **params):
    answer = client.get("/backups/notes", params={"name": name, **params})
    assert answer.status_code == 200, answer.text
    return answer.json()


def test_the_notes_in_a_backup_are_listed_the_different_ones_first(client, kept):
    name, ids = kept
    body = _look(client, name)
    assert body["total"] == 3 and body["locked"] == 0
    state = {row["id"]: row["state"] for row in body["notes"]}
    assert state[ids["spoiled"]] == "changed" and state[ids["same"]] == "same" and state[ids["gone"]] in {"gone", "bin"}
    assert body["notes"][-1]["id"] == ids["same"]
    assert body["notes"][-1]["title"] == "Library card" and body["notes"][-1]["category"] == "Home"


def test_a_search_reads_the_whole_note(client, kept):
    name, ids = kept
    assert [row["id"] for row in _look(client, name, q="WATER flour")["notes"]] == [ids["spoiled"]]
    assert _look(client, name, q="nothing like this")["total"] == 0


def test_a_note_is_read_and_brought_back_as_a_copy(client, kept):
    name, ids = kept
    whole = client.get("/backups/note", params={"name": name, "id": ids["spoiled"]}).json()
    assert "Flour 500 g" in whole["content"]
    made = client.post("/backups/note/bring-back", json={"name": name, "id": ids["spoiled"]})
    assert made.status_code == 201, made.text
    copy = client.get(f"/entries/{made.json()['id']}").json()
    assert copy["content"].startswith("# Bread (copy)\n\nFlour 500 g") and copy["category"] == "Home" and "kept" in copy["tags"]
    assert client.get(f"/entries/{ids['spoiled']}").json()["content"] == "# Bread\n\nxx"
    # One that is not here keeps its own title.
    back = client.post("/backups/note/bring-back", json={"name": name, "id": ids["gone"]}).json()
    assert client.get(f"/entries/{back['id']}").json()["content"].startswith("# Tyre pressures\n")


def test_the_copy_keeps_the_day_it_was_written(client, kept):
    name, ids = kept
    path = backup.backup_path(name, deps.get_config().data_dir)
    with backup.readable(path) as plain:
        old = sqlite3.connect(plain)
        written = old.execute("SELECT created_at FROM entries WHERE id = ?", (ids["gone"],)).fetchone()[0]
        old.close()
    back = client.post("/backups/note/bring-back", json={"name": name, "id": ids["gone"]}).json()
    assert client.get(f"/entries/{back['id']}").json()["created_at"][:19] == written.replace(" ", "T")[:19]


def test_the_backup_itself_is_never_written(client, kept):
    name, ids = kept
    path = backup.backup_path(name, deps.get_config().data_dir)
    before = path.read_bytes()
    _look(client, name, q="bread")
    client.post("/backups/note/bring-back", json={"name": name, "id": ids["spoiled"]})
    assert path.read_bytes() == before


def test_a_private_note_is_counted_while_locked_and_comes_back_private(client, unlocked_vault):  # noqa: ARG001
    from tessellate.core import vault

    made = client.post("/entries", json={"content": "# Door code\n\nIt is 4471.", "private": True}).json()
    name = client.post("/backups").json()["name"]
    row = _look(client, name)["notes"][0]
    assert row["title"] == "Door code" and row["is_private"] is True
    back = client.post("/backups/note/bring-back", json={"name": name, "id": made["id"]}).json()
    assert client.get(f"/entries/{back['id']}").json()["is_private"] is True
    vault.close()
    shut = _look(client, name)
    assert shut["notes"] == [] and shut["locked"] == 1
    refused = client.get("/backups/note", params={"name": name, "id": made["id"]})
    assert refused.status_code == 404


def test_a_note_made_private_since_is_not_shown_while_locked(client, unlocked_vault):  # noqa: ARG001
    from tessellate.core import vault

    note = client.post("/entries", json={"content": "# Diary\n\nA hard day."}).json()
    name = client.post("/backups").json()["name"]
    shut_away = client.post(f"/entries/{note['id']}/privacy", json={"private": True})
    assert shut_away.status_code == 200
    back = client.post("/backups/note/bring-back", json={"name": name, "id": note["id"]}).json()
    assert client.get(f"/entries/{back['id']}").json()["is_private"] is True
    vault.close()
    shut = _look(client, name)
    assert shut["notes"] == [] and shut["locked"] == 1


@pytest.mark.parametrize("name", ["nothing.db", "../notebook.db"])
def test_a_name_that_is_no_backup_is_not_found(client, name):
    missing = client.get("/backups/notes", params={"name": name})
    assert missing.status_code == 404


def test_a_damaged_backup_says_so(client, kept):
    name, _ = kept
    path = backup.backup_path(name, deps.get_config().data_dir)
    path.write_bytes(path.read_bytes()[:200])
    answer = client.get("/backups/notes", params={"name": name})
    assert answer.status_code == 422 and "damaged" in answer.json()["detail"].lower()
