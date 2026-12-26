"""One thing can be taken out of a backup (L-general-4644).

A backup's only action was Restore, which swaps the whole notebook: last week's
note cost this week's work. "Look inside" lists what the copy has that is gone,
in the bin or different now, and brings back only what was asked for. Each test
is a round trip through the app's own routes.
"""

from __future__ import annotations

import io
import shutil
import sqlite3
from pathlib import Path

import pytest

from tessellate.core import backup, crypto, deps, vault

PNG = b"\x89PNG\r\n\x1a\n" + b"a picture of a fern" * 40


def _data() -> Path:
    return Path(deps.get_config().data_dir)


def _note(client, text: str) -> dict:
    made = client.post("/entries", json={"content": text})
    assert made.status_code in (200, 201), made.text
    return made.json()


def _upload(client, name: str = "fern.png", data: bytes = PNG) -> dict:
    made = client.post("/media/upload", files={"file": (name, io.BytesIO(data), "image/png")})
    assert made.status_code in (200, 201), made.text
    return made.json()


def _back_up(client) -> str:
    return client.post("/backups").json()["name"]


def _inside(client, name: str) -> dict:
    answer = client.get("/backups/inside", params={"name": name})
    assert answer.status_code == 200, answer.text
    return answer.json()


def _row(client, name: str, title: str) -> dict:
    return next(row for row in _inside(client, name)["items"] if title in row["title"])


def _bring(client, name: str, *rows: dict) -> dict:
    answer = client.post("/backups/bring-back", json={"name": name, "keys": [row["key"] for row in rows]})
    assert answer.status_code == 200, answer.text
    return answer.json()


def _purge(client, note_id: int) -> None:
    answer = client.delete(f"/entries/{note_id}")
    assert answer.status_code == 200
    answer = client.delete(f"/entries/{note_id}/purge")
    assert answer.status_code == 200


def _notes(client) -> dict[str, dict]:
    return {row["content"].split("\n")[0]: row for row in client.get("/entries").json()}


def test_a_backup_of_what_is_here_has_nothing_to_bring_back(client):
    _note(client, "the fern")
    seen = _inside(client, _back_up(client))
    assert seen["items"] == [] and seen["more"] == 0 and seen["private"] == 0


def test_a_note_gone_for_good_comes_back_with_its_picture_file_and_link(client):
    picture = _upload(client)
    other = _note(client, "the moss")
    lost = _note(client, f"the fern\n\n![fern]({picture['url']})")
    kept = client.post(f"/entries/{lost['id']}/files", files={"file": ("plan.txt", io.BytesIO(b"water weekly"), "text/plain")})
    assert kept.status_code in (200, 201), kept.text
    linked = client.post(f"/entries/{lost['id']}/links", json={"target_id": other["id"]})
    assert linked.status_code in (200, 201), linked.text
    name = _back_up(client)
    _purge(client, lost["id"])
    client.delete(f"/media/{picture['id']}")
    _note(client, "written after the backup")

    row = _row(client, name, "the fern")
    assert row["why"] == "gone" and row["kind"] == "note"
    done = _bring(client, name, row)
    assert done["back"] == 1

    back = _notes(client)
    assert {"the fern", "the moss", "written after the backup"} <= set(back), "and nothing else was touched"
    note = back["the fern"]
    answer = client.get(picture["url"])
    assert answer.content == PNG, "its picture came with it"
    files = client.get(f"/entries/{note['id']}").json()["attachments"]
    assert [f["filename"] for f in files] == ["plan.txt"]
    answer = client.get(f"/files/{files[0]['id']}")
    assert answer.content == b"water weekly"
    links = client.get(f"/entries/{note['id']}").json()["links"]
    assert [link["entry_id"] for link in links] == [other["id"]], "and its link, to the note that never left"
    assert not [r for r in _inside(client, name)["items"] if r["kind"] == "note"], "it is here now, so it is not offered again"


def test_a_note_brought_back_and_edited_is_different_not_gone_again(client):
    lost = _note(client, "the fern")
    name = _back_up(client)
    _purge(client, lost["id"])
    _bring(client, name, _row(client, name, "the fern"))
    note = _notes(client)["the fern"]
    client.put(f"/entries/{note['id']}", json={"content": "the fern, watered"})
    assert [r["why"] for r in _inside(client, name)["items"]] == ["changed"]


def test_a_note_in_the_bin_comes_out_of_it(client):
    lost = _note(client, "the fern")
    name = _back_up(client)
    client.delete(f"/entries/{lost['id']}")
    row = _row(client, name, "the fern")
    assert row["why"] == "bin"
    _bring(client, name, row)
    assert _notes(client)["the fern"]["id"] == lost["id"]


def test_a_note_changed_since_gets_its_old_words_and_keeps_the_new_ones_in_its_history(client):
    note = _note(client, "the fern as it was")
    name = _back_up(client)
    client.put(f"/entries/{note['id']}", json={"content": "the fern as it is now"})
    row = _row(client, name, "the fern as it was")
    assert row["why"] == "changed"
    _bring(client, name, row)
    answer = client.get(f"/entries/{note['id']}")
    assert answer.json()["content"] == "the fern as it was"
    assert "the fern as it is now" in client.get(f"/entries/{note['id']}/history").text


def test_a_document_comes_back_and_a_changed_one_keeps_its_newer_version(client):
    gone = client.post("/documents", json={"title": "Moss guide", "content": "all about moss"}).json()
    kept = client.post("/documents", json={"title": "Fern guide", "content": "all about ferns"}).json()
    name = _back_up(client)
    client.delete(f"/documents/{gone['id']}")
    client.delete(f"/documents/{gone['id']}/purge")
    client.put(f"/documents/{kept['id']}", json={"content": "ferns, rewritten"})
    moss, fern = _row(client, name, "Moss guide"), _row(client, name, "Fern guide")
    assert (moss["why"], fern["why"]) == ("gone", "changed")
    assert _bring(client, name, moss, fern)["back"] == 2
    titles = {d["title"]: d["id"] for d in client.get("/documents").json()}
    answer = client.get(f"/documents/{titles['Moss guide']}")
    assert answer.json()["content"] == "all about moss"
    answer = client.get(f"/documents/{kept['id']}")
    assert answer.json()["content"] == "all about ferns"
    versions = client.get(f"/documents/{kept['id']}/revisions").json()
    texts = [client.get(f"/documents/{kept['id']}/revisions/{v['id']}").text for v in versions]
    assert any("ferns, rewritten" in text for text in texts)


@pytest.mark.parametrize("emptied", [False, True])
def test_a_picture_alone_comes_back(client, emptied):
    picture = _upload(client)
    name = _back_up(client)
    token = client.delete(f"/media/{picture['id']}").json()["undo_token"]
    if emptied:
        answer = client.delete(f"/file-bin/{token}")
        assert answer.status_code == 200
    row = _row(client, name, "fern.png")
    assert row["kind"] == "picture" and row["why"] == ("gone" if emptied else "bin")
    _bring(client, name, row)
    answer = client.get(picture["url"])
    assert answer.content == PNG
    assert _inside(client, name)["items"] == []
    assert not [i for i in client.get("/library").json()["items"] if i["kind"] == "archived"], "not in the bin as well"


def test_a_file_taken_off_a_note_comes_back_to_it(client):
    note = _note(client, "the fern")
    made = client.post(f"/entries/{note['id']}/files", files={"file": ("plan.txt", io.BytesIO(b"water weekly"), "text/plain")}).json()
    name = _back_up(client)
    client.delete(f"/files/{made['attachments'][0]['id']}")
    row = _row(client, name, "the fern")
    assert row["missing"] == 1
    _bring(client, name, row)
    files = client.get(f"/entries/{note['id']}").json()["attachments"]
    assert [f["filename"] for f in files] == ["plan.txt"]


def test_a_backup_from_before_newer_columns_still_opens(client):
    """An old backup lacks what later versions added; the copy is brought up to date, never the file."""
    lost = _note(client, "the fern")
    name = _back_up(client)
    path = backup.backup_path(name, _data())
    from tessellate.core.backup_read import readable

    old = _data() / "backups" / "memorymap-20200101-000000.db"
    with readable(path) as plain:
        old.write_bytes(Path(plain).read_bytes())
    with sqlite3.connect(old) as connection:
        connection.execute("ALTER TABLE documents DROP COLUMN threads")
        connection.execute("DROP TABLE promise_marks")
    before = old.read_bytes()
    _purge(client, lost["id"])
    row = _row(client, old.name, "the fern")
    _bring(client, old.name, row)
    assert "the fern" in _notes(client)
    assert old.read_bytes() == before, "looking inside does not write to the backup"


def test_a_private_note_comes_back_private_with_its_file_sealed(client):
    vault.set_key(crypto.new_dek())
    note = _note(client, "the secret fern")
    client.post(f"/entries/{note['id']}/files", files={"file": ("plan.txt", io.BytesIO(b"water weekly"), "text/plain")})
    answer = client.post(f"/entries/{note['id']}/privacy", json={"private": True})
    assert answer.status_code == 200
    name = _back_up(client)
    _purge(client, note["id"])
    _bring(client, name, _row(client, name, "the secret fern"))
    back = client.get(f"/entries/{_notes(client)['the secret fern']['id']}").json()
    assert back["is_private"] is True
    answer = client.get(f"/files/{back['attachments'][0]['id']}")
    assert answer.content == b"water weekly"
    on_disk = [p.read_bytes() for p in (_data() / "uploads").iterdir()]
    assert on_disk and not any(b"water weekly" in data for data in on_disk)
    with sqlite3.connect(deps.get_config().db_path) as connection:
        assert not connection.execute("SELECT 1 FROM entries WHERE content LIKE '%secret fern%'").fetchall()


def test_a_thing_from_another_space_is_not_called_gone_and_goes_back_to_its_own(client):
    work = {"X-Workspace-ID": "work"}
    here = client.post("/entries", json={"content": "a work note that stays"}, headers=work).json()
    lost = client.post("/entries", json={"content": "a work note that goes"}, headers=work).json()
    name = _back_up(client)
    client.delete(f"/entries/{lost['id']}", headers=work)
    client.delete(f"/entries/{lost['id']}/purge", headers=work)
    seen = client.get("/backups/inside", params={"name": name}, headers={"X-Workspace-ID": "personal"}).json()
    assert [row["title"] for row in seen["items"]] == ["a work note that goes"]
    client.post("/backups/bring-back", json={"name": name, "keys": [seen["items"][0]["key"]]}, headers={"X-Workspace-ID": "personal"})
    notes = client.get("/entries", headers=work).json()
    assert {n["content"] for n in notes} == {"a work note that stays", "a work note that goes"}
    assert here["id"] in {n["id"] for n in notes}


def test_a_board_comes_back_with_its_cards(client):
    card = _note(client, "a card's note")
    board = client.post("/whiteboard/boards", json={"name": "Garden plan"})
    assert board.status_code in (200, 201), board.text
    at = board.json()["id"]
    placed = client.post("/whiteboard/nodes", json={"entry_id": card["id"], "board_id": at, "x": 10, "y": 20})
    assert placed.status_code in (200, 201), placed.text
    name = _back_up(client)
    _purge(client, at)
    row = _row(client, name, "Garden plan")
    assert row["kind"] == "board" and row["why"] == "gone"
    done = _bring(client, name, row)["items"][0]
    canvas = client.get("/whiteboard/", params={"board_id": done["id"]})
    assert [node["entry_id"] for node in canvas.json()["nodes"]] == [card["id"]]


def test_a_board_in_the_bin_comes_out_of_it(client):
    at = client.post("/whiteboard/boards", json={"name": "Garden plan"}).json()["id"]
    name = _back_up(client)
    client.delete(f"/entries/{at}")
    row = _row(client, name, "Garden plan")
    assert row["why"] == "bin"
    assert _bring(client, name, row)["items"][0] | {"files": []} == {"kind": "board", "id": at, "why": "bin", "version": None, "files": []}
    answer = client.get("/whiteboard/", params={"board_id": at})
    assert answer.status_code == 200


def test_the_answer_names_what_an_undo_takes_back(client):
    note = _note(client, "the fern as it was")
    client.post(f"/entries/{note['id']}/files", files={"file": ("plan.txt", io.BytesIO(b"water weekly"), "text/plain")})
    name = _back_up(client)
    before = client.get(f"/entries/{note['id']}").json()
    client.delete(f"/files/{before['attachments'][0]['id']}")
    client.put(f"/entries/{note['id']}", json={"content": "the fern as it is now"})
    [done] = _bring(client, name, _row(client, name, "the fern"))["items"]
    here = client.get(f"/entries/{note['id']}").json()
    assert here["content"] == "the fern as it was"
    assert done["files"] == [here["attachments"][0]["id"]]
    client.delete(f"/files/{done['files'][0]}")
    client.post(f"/entries/{note['id']}/history/{done['version']}/restore")
    undone = client.get(f"/entries/{note['id']}").json()
    assert (undone["content"], undone["attachments"]) == ("the fern as it is now", [])


def test_a_full_disk_says_so_and_changes_nothing(client, monkeypatch):
    lost, kept = _note(client, "the fern"), _note(client, "the moss as it was")
    client.post(f"/entries/{lost['id']}/files", files={"file": ("plan.txt", io.BytesIO(b"water weekly"), "text/plain")})
    name = _back_up(client)
    _purge(client, lost["id"])
    client.put(f"/entries/{kept['id']}", json={"content": "the moss as it is now"})
    rows = [_row(client, name, "the fern"), _row(client, name, "the moss")]
    full = shutil.disk_usage(_data())._replace(free=3)
    monkeypatch.setattr("tessellate.entry.folder_files.shutil.disk_usage", lambda _path: full)
    answer = client.post("/backups/bring-back", json={"name": name, "keys": [row["key"] for row in rows]})
    assert answer.status_code == 507, answer.text
    assert set(_notes(client)) == {"the moss as it is now"}


def test_a_private_note_is_counted_and_not_shown_while_private_notes_are_locked(client):
    vault.set_key(crypto.new_dek())
    note = _note(client, "the secret fern")
    old = _back_up(client)
    answer = client.post(f"/entries/{note['id']}/privacy", json={"private": True})
    assert answer.status_code == 200
    sealed = _back_up(client)
    key = vault.key()
    try:
        vault.close()
        for name in (old, sealed):
            seen = _inside(client, name)
            assert "secret" not in str(seen), "words from before it was private are as private"
            assert seen["private"] == 1
            refused = client.post("/backups/bring-back", json={"name": name, "keys": [f"note:{note['id']}"]})
            assert refused.status_code == 409 and "secret" not in refused.text
    finally:
        vault.set_key(key)


def test_a_backup_that_is_not_there_or_will_not_open_says_so(client):
    answer = client.get("/backups/inside", params={"name": "nothing.db"})
    assert answer.status_code == 404
    bad = _data() / "backups" / "memorymap-20200101-000000.db"
    bad.parent.mkdir(exist_ok=True)
    bad.write_bytes(b"not a notebook" * 400)
    answer = client.get("/backups/inside", params={"name": bad.name})
    assert answer.status_code == 422 and "could not be read" in answer.text


def test_nothing_is_left_behind_in_the_temporary_folder(client, tmp_path, monkeypatch):
    import tempfile

    name = _back_up(client)
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    _inside(client, name)
    assert [p.name for p in tmp_path.iterdir() if p.name.startswith("tessellate")] == []
