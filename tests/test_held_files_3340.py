"""A file put into an unsaved note, message or board waits in the browser sealed, and a private one lands sealed.

L-general-3340. The browser keeps the bytes until Save so a reload or a crash loses nothing. They may turn out to be
a private note's, so they rest as ciphertext under a key the page asks for while the vault is open (`/kept-words/file-key`)
and holds in memory alone. The canary is planted in the picture's bytes and looked for in every file the server writes.
"""

from __future__ import annotations

import base64

import pytest

from tessellate.core import deps, sealed_files, sync_state, vault

CANARY = b"CANARYHELDZ"
PICTURE = b"\x89PNG\r\n\x1a\n" + CANARY


@pytest.fixture
def signed_in(client):
    token = client.post("/auth/setup", json={"password": "first-pass"}).json()["token"]
    client.headers.update({"X-Auth-Token": token})
    return client


def _keys(client, **headers) -> dict:
    return client.get("/kept-words/file-key", headers=headers).json()


def test_the_key_is_the_same_across_a_lock_and_is_never_the_vaults_own(signed_in):
    first = _keys(signed_in)
    raw = base64.b64decode(first["vault"])
    assert len(raw) == 32 and raw != vault.key()
    dek = vault.key()
    vault.close()
    signed_in_again = signed_in.post("/auth/unlock", json={"password": "first-pass"}).json()["token"]
    signed_in.headers.update({"X-Auth-Token": signed_in_again})
    assert vault.key() == dek and _keys(signed_in)["vault"] == first["vault"]


def test_without_a_vault_there_is_nothing_to_seal_with(client):
    got = _keys(client)
    assert got.pop("notebook") == sync_state.device_id(deps.get_config().data_dir), "what waits says whose it is"
    assert got == {"needed": False, "use": None, "vault": None, "space": None}


def test_a_shut_vault_says_a_key_is_needed_and_hands_none(signed_in, monkeypatch):
    monkeypatch.setattr(vault, "key", lambda: None)
    got = _keys(signed_in)
    assert got.pop("notebook") == sync_state.device_id(deps.get_config().data_dir)
    assert got == {"needed": True, "use": None, "vault": None, "space": None}


def test_a_private_spaces_files_wait_for_the_spaces_own_lock(signed_in, monkeypatch):
    space = signed_in.post("/spaces", json={"name": "Sealed", "is_private": True})
    assert space.status_code in (200, 201), space.text
    here = {"X-Workspace-ID": space.json()["id"]}
    monkeypatch.setattr("tessellate.api.routes_kept_words.spacelock.opened", lambda token: True)
    opened = _keys(signed_in, **here)
    assert opened["use"] == "space" and opened["space"] != opened["vault"]
    assert _keys(signed_in)["use"] == "vault"
    monkeypatch.setattr("tessellate.api.routes_kept_words.spacelock.opened", lambda token: False)
    assert _keys(signed_in)["space"] is None


def _on_disk() -> list[str]:
    return [str(p) for p in deps.get_config().data_dir.rglob("*") if p.is_file() and CANARY in p.read_bytes()]


def test_a_private_notes_picture_lands_sealed_before_the_note_is_made(signed_in):
    sent = signed_in.post("/media/upload", data={"private": "true"}, files={"file": ("shot.png", PICTURE, "image/png")})
    assert sent.status_code == 200, sent.text
    name = sent.json()["url"].rsplit("/", 1)[1]
    assert sealed_files.is_sealed(deps.get_config().data_dir / "media" / name)
    assert _on_disk() == []
    #: And stays so once the note is in, still readable by its owner.
    note = signed_in.post("/entries", json={"content": f"x ![shot](/media/{name})", "private": True})
    assert note.status_code in (200, 201), note.text
    assert _on_disk() == []
    assert CANARY in signed_in.get(f"/media/{name}").content


def test_a_private_upload_with_the_vault_shut_is_refused_not_written_plain(signed_in, monkeypatch):
    monkeypatch.setattr(vault, "key", lambda: None)
    sent = signed_in.post("/media/upload", data={"private": "true"}, files={"file": ("shot.png", PICTURE, "image/png")})
    assert sent.status_code == 409
    assert _on_disk() == []


def test_an_ordinary_upload_is_plain_as_before(signed_in):
    sent = signed_in.post("/media/upload", files={"file": ("shot.png", PICTURE, "image/png")}).json()
    assert not sealed_files.is_sealed(deps.get_config().data_dir / "media" / sent["url"].rsplit("/", 1)[1])


def test_an_upload_under_the_file_cap_never_spills_to_the_systems_temp_folder():
    """The form parser writes a part over its limit to a temp file, plain, before any route sees it."""
    from starlette.formparsers import MultiPartParser

    from tessellate.api import app, routes_files  # noqa: F401

    assert MultiPartParser.spool_max_size >= routes_files.MAX_FILE_BYTES
