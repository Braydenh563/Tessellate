"""What a phone on the network cannot do, and how a session ends (audit w-security-1222, C1 to C4).

Each one was driven against a running copy first: a signed-in phone deleted
every backup and the sign-in record, a removed phone kept reading through the
session a password change had handed it, a tool's token outlived a reset, and
one dictated clip from a phone started a model download on the computer.
"""

from __future__ import annotations

import os
import sys
import types
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from tessellate.ai import voice
from tessellate.api import routes_auth
from tessellate.core import backup, clock, deps, lantrust, mcp_clients, vault
from tests.fakes import FakeEmbeddingService, FakeOllama

PASSWORD = "testpassword123"
NEW = "testpassword456"
HERE = {"base_url": "http://127.0.0.1:8000", "client": ("127.0.0.1", 5555)}


@pytest.fixture
def app(app_state):
    from tessellate.api.app import create_app

    deps.override_ai(ollama=FakeOllama(running=False), embeddings=FakeEmbeddingService(available=False))
    routes_auth._active_tokens.clear()
    routes_auth._clear_unlock_failures()
    return create_app()


@pytest.fixture
def here(app):
    client = TestClient(app, **HERE)
    client.headers["X-Auth-Token"] = client.post("/auth/setup", json={"password": PASSWORD}).json()["token"]
    return client


@pytest.fixture
def phone(app, here):
    """A phone the owner allowed, signed in, and its id on the list of devices."""
    away = TestClient(app, client=("192.168.1.50", 1234))
    away.post("/auth/unlock", json={"password": PASSWORD})
    waiting = here.get("/auth/lan-access").json()["pending"][0]["id"]
    here.post(f"/auth/lan-devices/{waiting}/allow")
    away.headers["X-Auth-Token"] = away.post("/auth/unlock", json={"password": PASSWORD}).json()["token"]
    away.device_id = waiting
    return away


def _sign_in(client, password):
    client.headers["X-Auth-Token"] = client.post("/auth/unlock", json={"password": password}).json()["token"]


def test_a_phone_cannot_take_the_backups_or_the_record_of_what_it_did(here, phone):
    name = here.post("/backups").json()["name"]
    for method, path, body in (
        ("DELETE", f"/backups/{name}", None),
        ("PUT", "/backups/retention", {"keep": 1, "confirm": True}),
        ("POST", "/backups/replace", {"names": [name]}),
        ("DELETE", "/audit?entity_type=user", None),
        ("DELETE", "/logs/lag", None),
    ):
        answer = phone.request(method, path, json=body)
        assert answer.status_code == 403, (method, path, answer.status_code)
        assert "Not available on this device" in answer.json()["detail"]
    assert [b["name"] for b in here.get("/backups").json()] == [name]
    sent = phone.post("/backups")
    assert sent.status_code == 201, "making one is still allowed"
    sent = here.delete(f"/backups/{name}")
    assert sent.status_code == 200


def _names(client):
    return [b["name"] for b in client.get("/backups").json()]


def test_a_phone_cannot_push_the_owners_backups_out_by_making_more(here, phone, tmp_path):
    """With three kept, four backups from a phone deleted every one the owner had, in the second folder too."""
    second = tmp_path / "second"
    second.mkdir()
    deps.get_config().set_preference("backup_copy_dir", str(second))
    sent = here.put("/backups/retention", json={"keep": 3, "confirm": True})
    assert sent.status_code == 200
    mine = [here.post("/backups").json()["name"] for _ in range(3)]
    codes = [phone.post("/backups").status_code for _ in range(5)]
    assert codes == [201, 201, 201, 429, 429]
    assert set(mine) <= set(_names(here)) and len(_names(here)) == 6
    assert set(mine) <= {p.name for p in second.iterdir()}
    #: Nor do they count when the computer makes the next one.
    fourth = here.post("/backups").json()["name"]
    assert {*mine[1:], fourth} <= set(_names(here)) and mine[0] not in _names(here)
    assert here.put("/backups/retention", json={"keep": 3}).json()["would_remove"] == 0


def test_a_phone_can_make_one_again_a_day_later(here, phone):
    first = [phone.post("/backups").json()["name"] for _ in range(3)]
    folder = backup.backups_dir(deps.get_config().data_dir)
    for name in first:
        old = clock.utc().timestamp() - 25 * 3600
        os.utime(folder / name, (old, old))
    sent = phone.post("/backups")
    assert sent.status_code == 201
    left = _names(here)
    assert len(left) == 3 and first[0] not in left
    assert here.get("/backups").json()[0]["origin_words"] == "Made from another device"


def test_a_skill_runs_copies_do_not_push_the_owners_backups_out(here, monkeypatch):
    """The sibling: a skill run's silent copy, which any device can start, counted against the same number."""
    config = deps.get_config()
    mine = [here.post("/backups").json()["name"] for _ in range(2)]
    monkeypatch.setattr(backup, "SKILL_SNAPSHOT_GAP_MINUTES", 0)
    for _ in range(4):
        assert backup.skill_snapshot(config.db_path, config.data_dir, 2)
    origins = [b["origin"] for b in here.get("/backups").json()]
    assert set(mine) <= set(_names(here)) and origins.count("skill") == 3


def test_a_phones_backup_does_not_stand_in_for_the_daily_one(here, phone):
    config = deps.get_config()
    phone.post("/backups")
    assert backup.backup_is_due(config.db_path, config.data_dir)
    here.post("/backups")
    assert not backup.backup_is_due(config.db_path, config.data_dir)


@pytest.mark.parametrize("ends", ["remove", "lan off"])
@pytest.mark.parametrize("how", ["change-password", "rotate-vault-key"])
def test_a_removed_phone_loses_the_session_it_was_handed_later(here, phone, how, ends):
    here.post("/entries", json={"content": "a private line", "is_private": True})
    body = {"current_password": PASSWORD}
    now = PASSWORD
    if how == "change-password":
        body["new_password"] = now = NEW
    phone.headers["X-Auth-Token"] = phone.post(f"/auth/{how}", json=body).json()["token"]
    _sign_in(here, now)
    assert phone.get("/entries").status_code == 200
    if ends == "remove":
        sent = here.delete(f"/auth/lan-devices/{phone.device_id}")
        assert sent.status_code == 200
    else:
        sent = here.post("/auth/lan-access", json={"enabled": False})
        assert sent.status_code == 200
    assert phone.get("/entries").status_code == 401


def _recover(here, app):
    key = here.post("/auth/recovery-key", json={"current_password": PASSWORD}).json()["recovery_key"]
    return TestClient(app, **HERE).post("/auth/recover", json={"recovery_key": key, "new_password": NEW})


def _rotate(here, _app):
    here.post("/entries", json={"content": "a private line", "is_private": True})
    return here.post("/auth/rotate-vault-key", json={"current_password": PASSWORD})


def _restore(here, _app):
    return here.post("/backups/restore", json={"name": here.post("/backups").json()["name"]})


@pytest.mark.parametrize("how", [_recover, _rotate, _restore])
def test_a_tool_token_ends_with_every_other_session(here, app, how):
    _, token = mcp_clients.create("an outside tool", writes=True)
    assert mcp_clients.match(token) is not None
    answer = how(here, app)
    assert answer.status_code == 200, answer.text
    assert mcp_clients.match(token) is None


def test_a_reset_ends_a_tool_token_too(here):
    _, token = mcp_clients.create("an outside tool", writes=True)
    routes_auth.end_every_session()  # what `/auth/reset` ends on
    assert mcp_clients.match(token) is None and vault.key() is None


@pytest.fixture
def whisper(monkeypatch):
    made: list[str] = []

    class Model:
        def __init__(self, size, **_kwargs):
            made.append(size)

        def transcribe(self, *_args, **_kwargs):
            return iter([types.SimpleNamespace(text="hello", start=0, end=1)]), None

    stub = types.ModuleType("faster_whisper")
    stub.WhisperModel = Model
    monkeypatch.setitem(sys.modules, "faster_whisper", stub)
    monkeypatch.setattr(voice, "whisper_available", lambda: True)
    monkeypatch.setattr(voice, "_loaded", None)
    return made


def _installed(yes: bool):
    return lambda: {size: {"installed": yes, "bytes": 0, "approx": ""} for size in voice.WHISPER_SIZES}


CLIP = {"file": ("a.webm", b"\x1aE\xdf\xa3" + b"0" * 2000, "audio/webm")}


def test_a_phone_cannot_start_a_dictation_model_download(here, phone, whisper, monkeypatch):
    monkeypatch.setattr(voice, "model_states", _installed(False))
    recording = here.post("/recordings", json={"mime": "audio/webm"}).json()["id"]
    for answer in (
        phone.post("/voice/transcribe", files=CLIP),
        phone.post(f"/recordings/{recording}/transcribe"),
        phone.post(f"/recordings/{recording}/transcribe/start"),
    ):
        assert answer.status_code == 403, answer.text
        assert "dictation model" in answer.json()["detail"]
    assert whisper == []


def test_a_phone_dictates_once_the_model_is_here(phone, whisper, monkeypatch):
    monkeypatch.setattr(voice, "model_states", _installed(True))
    sent = phone.post("/voice/transcribe", files=CLIP)
    assert sent.json()["text"] == "hello"


def test_this_computer_still_downloads_on_first_use(here, whisper, monkeypatch):
    monkeypatch.setattr(voice, "model_states", _installed(False))
    sent = here.post("/voice/transcribe", files=CLIP)
    assert sent.status_code == 200
    assert whisper


def test_a_phone_is_known_by_its_device(phone):
    assert lantrust.device_hash(phone.cookies.get(lantrust.DEVICE_COOKIE)) == phone.device_id


# L-general-3827: a phone was shown full folder paths, the computer's account name in them.

#: Live streams, which never end, and a page of its own.
_NOT_SWEPT = ("/mermaid-frame", "/changelog", "/openapi.json")


def _roots():
    import sys
    from pathlib import Path

    from tessellate.core import deps

    return [str(deps.get_config().data_dir), sys.prefix, str(Path.home()) + "/"]


def test_a_phone_is_shown_no_folder_of_the_computer(app, here, phone):
    here.post("/backups")
    leaks, read = {}, 0
    for path, methods in app.openapi()["paths"].items():
        if "get" not in methods or "{" in path or "stream" in path or path in _NOT_SWEPT:
            continue
        answer = phone.get(path)
        read += answer.status_code == 200
        if found := [root for root in _roots() if root in answer.text]:
            leaks[path] = found
    assert not leaks
    assert read > 100, "the sweep read the routes, not refusals"


def test_the_health_page_shows_a_phone_the_error_without_its_folder(here, phone):
    """The Logs page took the folders out and Health, which shows the same lines, did not."""
    import logging

    logging.getLogger("tessellate.test").warning("could not read %s/uploads/a.png", _roots()[0])
    seen = phone.get("/debug/health").json()
    assert any("could not read" in row["message"] for row in seen["recent_errors"])
    assert _roots()[0] not in phone.get("/debug/health").text
    assert _roots()[0] in here.get("/debug/health").text


def test_the_computer_itself_still_sees_where_things_are(here):
    data = _roots()[0]
    assert here.get("/storage").json()["data_dir"] == data
    assert here.get("/files/exports").json()["path"].startswith(data)
    assert here.get("/capabilities").json()["features"]["mcp"]["config"]["env"]["TESSELLATE_DATA_DIR"] == data


def test_a_phones_support_bundle_and_logs_name_no_folder(here, phone):
    import io
    import logging
    import zipfile

    data, prefix, home = _roots()
    logging.getLogger("tessellate.errors").error("could not write %s/exports/a.png nor %skeep.txt", data, home)

    def read(client):
        with zipfile.ZipFile(io.BytesIO(client.get("/support-bundle").content)) as bundle:
            return "".join(bundle.read(name).decode() for name in bundle.namelist())

    assert data in read(here)
    for said in (read(phone), phone.get("/logs").text):
        assert "data/exports/a.png" in said and "~/keep.txt" in said
        assert not [root for root in (data, prefix, home) if root in said]


def test_a_full_disk_says_the_folders_name_to_a_phone(here, phone, monkeypatch):
    from tessellate.core import diskspace

    monkeypatch.setattr(diskspace, "has_room_for", lambda *a: False)
    big = {"content": "x" * 2_000_000}
    data = _roots()[0]
    assert data in here.post("/entries", json=big).text
    answer = phone.post("/entries", json=big)
    assert answer.status_code == 507 and data not in answer.text and "Your notebook is in data." in answer.json()["hint"]


def test_a_windows_path_is_named_however_it_is_written(phone, monkeypatch):
    from starlette.requests import Request

    from tessellate.api import this_computer

    monkeypatch.setattr(this_computer.deps, "get_config", lambda: SimpleNamespace(data_dir="/Users/Bob/Notes"))
    far = Request({"type": "http", "headers": [], "client": ("192.168.1.50", 1)})
    for said in ("/users/bob/notes/a", "\\Users\\Bob\\Notes/a", "\\\\Users\\\\Bob\\\\Notes/a"):
        assert this_computer.without_folders(far, {"x": [said]}) == {"x": ["Notes/a"]}
    assert this_computer.without_folders(far, "/Users/Bob/Notes-old") == "/Users/Bob/Notes-old"
