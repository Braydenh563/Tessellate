"""L-general-991: Settings, Data: delete everything, behind the password and a
typed word, with a copy of the notebook kept first (the owner, 2026-12-20)."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tessellate.api import routes_auth
from tessellate.core import backup, deps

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
    assert backup.notebook_counts(Path(deps.get_config().data_dir) / "backups" / body["backup"])["notes"] >= 2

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
