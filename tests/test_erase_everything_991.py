"""L-general-991: Settings, Data: delete everything, behind the password and a
typed word, with a copy of the notebook kept first (the owner, 2026-12-20)."""

from __future__ import annotations

import io
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests._app_js import JS_DIR
from tessellate.api import routes_auth
from tessellate.core import backup, backup_read, deps

PASSWORD = "testpassword123"


@pytest.fixture()
def here(app_state):
    from tessellate.api.app import create_app

    routes_auth._active_tokens.clear()
    routes_auth._clear_unlock_failures()
    client = TestClient(create_app(), base_url="http://localhost:8000", client=("127.0.0.1", 50001))
    token = client.post("/auth/setup", json={"password": PASSWORD}).json()["token"]
    client.headers["X-Auth-Token"] = token
    return client


def _fill(client) -> dict:
    space = client.post("/spaces", json={"name": "Garden club"}).json()["id"]
    note = client.post("/entries", json={"content": "wombat budget"}).json()
    other = client.post("/entries", json={"content": "wombat in work"}, headers={"X-Workspace-ID": space}).json()
    binned = client.post("/entries", json={"content": "wombat binned"}).json()
    client.delete(f"/entries/{binned['id']}")
    client.post(f"/entries/{note['id']}/files", files={"file": ("a.txt", io.BytesIO(b"x"), "text/plain")})
    client.post("/documents", json={"title": "Wombat plan", "content": "wombat plan text", "file_type": "md"})
    client.post("/reminders", json={"text": "Feed the wombat", "due_at": "2030-12-14T09:00:00"})
    return {"space": space, "note": note["id"], "other": other["id"]}


def test_a_wrong_password_or_a_missing_word_deletes_nothing(here):
    _fill(here)
    wrong = here.post("/notebook/erase", json={"password": "not-it", "word": "DELETE"})
    assert wrong.status_code == 401
    no_word = here.post("/notebook/erase", json={"password": PASSWORD, "word": "dele"})
    assert no_word.status_code == 422 and "DELETE" in no_word.json()["detail"]
    assert here.get("/entries").json(), "the notes are still there"
    assert not [b for b in backup.list_backups(Path(deps.get_config().data_dir)) if b.get("origin") == "erase"]


def test_another_device_cannot_erase(app_state):
    from tessellate.api.app import create_app

    other = TestClient(create_app(), base_url="http://192.168.0.5:8000", client=("192.168.0.50", 50000))
    assert other.post("/notebook/erase", json={"password": PASSWORD, "word": "DELETE"}).status_code in (401, 403)


def test_erasing_empties_every_space_and_keeps_a_copy_and_the_account(here):
    made = _fill(here)
    done = here.post("/notebook/erase", json={"password": PASSWORD, "word": " delete "})
    assert done.status_code == 200, done.text
    body = done.json()
    assert body["erased"] is True and body["backup"]
    copies = {b["name"]: b for b in backup.list_backups(Path(deps.get_config().data_dir))}
    assert copies[body["backup"]]["origin"] == "erase"
    assert backup_read.notebook_counts(Path(deps.get_config().data_dir) / "backups" / body["backup"])["notes"] >= 2

    assert here.get("/entries").json() == []
    assert here.get("/entries", headers={"X-Workspace-ID": made["space"]}).status_code in (200, 404, 422)
    assert not [s for s in here.get("/spaces").json() if s["id"] == made["space"]]
    assert here.get("/documents").json() == []
    assert here.get("/reminders").json() == []
    found = here.get("/search", params={"q": "wombat"})
    assert found.status_code == 200 and found.json()["total"] == 0 and found.json()["hits"] == []
    assert not list(Path(deps.get_config().uploads_dir).iterdir())
    # The account and the session survive: the notebook is empty, not locked out.
    assert here.get("/auth/status").json()["setup_required"] is False
    assert here.post("/entries", json={"content": "a new start"}).status_code in (200, 201)


def test_a_locked_private_space_refuses_the_erase_and_deletes_nothing(here):
    """Review finding: a sealed space is out of every query, so it would survive as orphans."""
    from tessellate.core import spacelock

    spacelock.close_all()
    space = here.post("/spaces", json={"name": "Vault", "is_private": True}).json()["id"]
    here.post("/private-spaces/unlock", json={"secret": PASSWORD})
    here.post("/entries", json={"content": "secret wombat"}, headers={"X-Workspace-ID": space})
    here.post("/private-spaces/lock")
    got = here.post("/notebook/erase", json={"password": PASSWORD, "word": "DELETE"})
    assert got.status_code == 423 and "private" in got.json()["detail"].lower()
    assert not [b for b in backup.list_backups(Path(deps.get_config().data_dir)) if b.get("origin") == "erase"]
    spacelock.close_all()


def _files_of(data: Path) -> dict[str, bytes]:
    return {
        str(path.relative_to(data)): path.read_bytes()
        for name in ("media", "uploads", "recordings")
        for path in (data / name).rglob("*")
        if path.is_file()
    }


def test_the_copy_brings_back_the_pictures_and_files_too(here):
    """L-general-4646: the copy was the database alone, so Undo gave back notes whose pictures were gone."""
    data = Path(deps.get_config().data_dir)
    _fill(here)
    picture = here.post("/media/upload", files={"file": ("fern.png", io.BytesIO(b"\x89PNG\r\n\x1a\n fern"), "image/png")}).json()
    here.post("/entries", json={"content": f"![fern]({picture['url']})"})
    before = _files_of(data)
    assert len(before) == 2
    body = here.post("/notebook/erase", json={"password": PASSWORD, "word": "DELETE"}).json()
    assert _files_of(data) == {} and not (data / "undo-bin").exists()
    assert here.post("/backups/restore", json={"name": body["backup"]}).json()["files"] == 2
    assert _files_of(data) == before


def test_nothing_is_deleted_when_a_file_could_not_be_copied(here, monkeypatch):
    from tessellate.core import backup_files

    def full(*_args, **_kwargs):
        raise OSError(28, "No space left on device")

    _fill(here)
    monkeypatch.setattr(backup_files, "_copy_in", full)
    refused = here.post("/notebook/erase", json={"password": PASSWORD, "word": "DELETE"})
    assert refused.status_code == 507 and "nothing was deleted" in refused.json()["detail"]
    assert here.get("/entries").json()


def test_daily_backups_of_the_empty_notebook_never_push_the_copy_out(here):
    _fill(here)
    name = here.post("/notebook/erase", json={"password": PASSWORD, "word": "DELETE"}).json()["backup"]
    config = deps.get_config()
    for _ in range(3):
        backup.backup_now(config.db_path, config.data_dir, keep=1, origin="daily")
    assert name in [b["name"] for b in backup.list_backups(Path(config.data_dir))]


def test_erasing_takes_the_held_drafts_and_typed_words(here):
    """Kept behind the lock, they brought deleted words back into the empty notebook."""
    assert here.post("/private-spaces/unlock", json={"secret": PASSWORD}).status_code == 200
    kept = here.put("/kept-words", json={"fields": {"entry-content": "osprey"}, "add": True})
    assert kept.status_code == 200, kept.text
    assert "osprey" in here.get("/kept-words").text
    assert here.post("/notebook/erase", json={"password": PASSWORD, "word": "DELETE"}).status_code == 200
    assert "osprey" not in here.get("/kept-words").text


def test_the_outboxs_pictures_go_with_everything_else():
    """Security read of 2026-12-27: what a note waiting for the server carried stayed in this browser's own database."""
    source = (JS_DIR / "vault-unlock.js").read_text(encoding="utf-8")
    name = re.search(r'indexedDB\.open\("(\w+)"', (JS_DIR / "quick-note-files.js").read_text(encoding="utf-8"))[1]
    erase = source[source.index("  async function eraseKept()") :]
    assert f'indexedDB.deleteDatabase("{name}")' in erase[: erase.index("\n  }\n")]


def test_what_was_held_before_the_erase_never_lands_after_it(here):
    """Security read of 2026-12-27: another window's waiting change was sent into the emptied notebook. A held change says
    how old it is; one from before the erase is refused, one made since is taken, and one from another device too."""
    _fill(here)
    body = {"content": "osprey nest"}
    done = here.post("/notebook/erase", json={"password": PASSWORD, "word": "DELETE"})
    assert done.status_code == 200, done.text
    before = here.post("/entries", json=body, headers={"X-Held-For": "600000"})
    box = {"kind": "text", "data": {"content": "osprey"}, "x": 0, "y": 0, "width": 160, "height": 60}
    drawn = here.post("/whiteboard/objects", json=box, headers={"X-Held-For": "600000"})
    assert [before.status_code, drawn.status_code] == [410, 410], before.text
    assert before.json()["code"] == "erased_since" and "deleted" in before.json()["detail"]
    assert here.get("/entries").json() == []
    since = here.post("/entries", json=body, headers={"X-Held-For": "0"})
    assert since.status_code == 201, since.text
