"""L-general-784: a picture a private note embeds is sealed like the note.

L-general-643 sealed a private note's attachments, but a picture pasted into
its text is a `/media` upload, shared by filename between notes, and its bytes
in `media/` and its text columns (name, OCR, caption, vision reading) stayed
in clear. Each test plants a canary in the picture's bytes and caption and
scans `media/` and every row of the database for it in clear.
"""

from __future__ import annotations

import sqlite3

import pytest

from tessellate.core import crypto, deps, sealed_files, vault

PASSWORD = "first-pass"
#: Plain bytes that must never reach the disk in clear: canaries, not credentials.
CANARY = b"CANARYMEDIAZ"
PICTURE = b"\x89PNG\r\n\x1a\n" + CANARY


@pytest.fixture()
def signed_in(client):
    token = client.post("/auth/setup", json={"password": PASSWORD}).json()["token"]
    client.headers.update({"X-Auth-Token": token})
    client.token = token
    return client


def _upload(client) -> tuple[int, str]:
    got = client.post("/media/upload", files={"file": ("shot.png", PICTURE, "image/png")})
    assert got.status_code == 200, got.text
    body = got.json()
    captioned = client.post(f"/media/{body['id']}/caption", json={"text": "Caption " + CANARY.decode()})
    assert captioned.status_code == 200, captioned.text
    return body["id"], body["url"].rsplit("/", 1)[1]


def _note(client, name: str, private: bool) -> int:
    entry = client.post("/entries", json={"content": f"lab visit ![shot](/media/{name})"}).json()
    if private:
        _privacy(client, entry["id"], True)
    return entry["id"]


def _privacy(client, entry_id: int, private: bool) -> None:
    made = client.post(f"/entries/{entry_id}/privacy", json={"private": private})
    assert made.status_code == 200, made.text
    assert made.json()["is_private"] is private


def _db_rows() -> str:
    conn = sqlite3.connect(deps.get_config().db_path)
    try:
        return "\n".join(conn.iterdump())
    finally:
        conn.close()


def _media_hits() -> list[str]:
    folder = deps.get_config().data_dir / "media"
    return [p.name for p in folder.rglob("*") if p.is_file() and CANARY in p.read_bytes()]


def _raw(upload_id: int) -> tuple:
    conn = sqlite3.connect(deps.get_config().db_path)
    try:
        return conn.execute(
            "SELECT caption, original_name, in_private_note FROM media_uploads WHERE id = ?", (upload_id,)
        ).fetchone()
    finally:
        conn.close()


def _sealed(name: str) -> bool:
    return sealed_files.is_sealed(deps.get_config().data_dir / "media" / name)


def _assert_sealed(client, upload_id: int, name: str) -> None:
    assert _media_hits() == []
    assert CANARY.decode() not in _db_rows()
    caption, original_name, _flag = _raw(upload_id)
    assert crypto.is_encrypted(caption) and crypto.is_encrypted(original_name)
    #: Still opens for the person holding the key.
    served = client.get(f"/media/{name}")
    assert served.content == PICTURE
    meta = client.get(f"/media/meta/{name}")
    assert CANARY.decode() in meta.json()["caption"]


def _assert_plain(upload_id: int, name: str) -> None:
    assert not _sealed(name)
    assert _media_hits() == [name]
    caption, original_name, flag = _raw(upload_id)
    assert caption == "Caption " + CANARY.decode() and original_name == "shot.png"
    assert not flag


def test_a_note_made_private_seals_its_picture_and_made_public_opens_it(signed_in):
    client = signed_in
    upload_id, name = _upload(client)
    entry_id = _note(client, name, private=False)
    _assert_plain(upload_id, name)

    _privacy(client, entry_id, True)
    _assert_sealed(client, upload_id, name)

    _privacy(client, entry_id, False)
    _assert_plain(upload_id, name)


def test_a_picture_pasted_into_a_private_note_lands_sealed(signed_in):
    client = signed_in
    entry_id = _note(client, "nothing.png", private=True)
    upload_id, name = _upload(client)
    edited = client.put(f"/entries/{entry_id}", json={"content": f"lab ![shot](/media/{name})"})
    assert edited.status_code == 200, edited.text
    _assert_sealed(client, upload_id, name)

    #: A caption written while it is sealed goes in sealed.
    client.post(f"/media/{upload_id}/caption", json={"text": "New " + CANARY.decode()})
    assert crypto.is_encrypted(_raw(upload_id)[0])

    #: Edited out of the only private note that embeds it: plain again.
    client.put(f"/entries/{entry_id}", json={"content": "lab, no picture"})
    assert not _sealed(name)
    assert _raw(upload_id)[0] == "New " + CANARY.decode()


def test_a_shared_picture_stays_sealed_while_any_private_note_embeds_it(signed_in):
    client = signed_in
    upload_id, name = _upload(client)
    public_id = _note(client, name, private=False)
    first = _note(client, name, private=True)
    second = _note(client, name, private=True)
    _assert_sealed(client, upload_id, name)
    #: The public note still shows it while the key is loaded.
    served = client.get(f"/media/{name}")
    assert served.status_code == 200

    _privacy(client, first, False)
    _assert_sealed(client, upload_id, name)  # the second still embeds it

    _privacy(client, second, False)
    _assert_plain(upload_id, name)
    assert public_id


def test_a_purged_private_note_releases_its_picture(signed_in):
    client = signed_in
    upload_id, name = _upload(client)
    _note(client, name, private=False)
    entry_id = _note(client, name, private=True)
    assert _sealed(name)
    binned = client.delete(f"/entries/{entry_id}")
    assert binned.status_code == 200
    assert _sealed(name), "a binned note keeps its picture sealed: the bin restores it"
    purged = client.delete(f"/entries/{entry_id}/purge")
    assert purged.status_code == 200, purged.text
    _assert_plain(upload_id, name)


def test_a_locked_vault_refuses_a_sealed_picture(signed_in):
    client = signed_in
    _upload_id, name = _upload(client)
    _note(client, name, private=True)
    client.post("/auth/lock")
    vault.close()
    reply = client.get(f"/media/{name}")
    assert reply.status_code in (401, 409, 423)
    assert CANARY not in reply.content


def test_pictures_an_older_version_left_plain_are_swept_at_unlock(signed_in):
    """Existing data: a picture flagged as a private note's, with plain bytes
    and plain text, is sealed by the sweep the next grant runs."""
    from tessellate.entry import private_files

    client = signed_in
    upload_id, name = _upload(client)
    _note(client, name, private=True)
    path = deps.get_config().data_dir / "media" / name
    with vault.request_scope(client.token):
        sealed_files.unseal(path)
    conn = sqlite3.connect(deps.get_config().db_path)
    conn.execute("UPDATE media_uploads SET caption = ? WHERE id = ?", ("Caption " + CANARY.decode(), upload_id))
    conn.commit()
    conn.close()
    assert _media_hits()

    with vault.request_scope(client.token):
        assert private_files.seal_legacy() == 1
        assert private_files.seal_legacy() == 0  # idempotent
    _assert_sealed(client, upload_id, name)
