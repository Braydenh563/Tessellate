"""A tag renamed, deleted or added while private notes are locked: the open items are done, the private ones are left
as they lie and counted, and nothing raises."""

from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy import text as sql

from tessellate.core import vault
from tessellate.core.database import MediaUpload

PASSWORD = "correct horse battery"


@pytest.fixture()
def made(client, session):
    token = client.post("/auth/setup", json={"password": PASSWORD}).json()["token"]
    client.headers.update({"X-Auth-Token": token})
    open_note = client.post("/entries", json={"content": "open", "tags": ["old"]}).json()["id"]
    secret = client.post("/entries", json={"content": "secret", "tags": ["old"], "private": True}).json()["id"]
    upload = client.post("/media/upload", files={"file": ("p.png", b"\x89PNG\r\n\x1a\n" + b"0" * 40, "image/png")})
    assert upload.status_code < 300, upload.text
    media = session.scalar(select(MediaUpload.id))
    answer = client.post("/library/meta/bulk", json={"kind": "media", "ids": [media], "add": ["old"]})
    assert answer.status_code == 200
    with vault.acting_for(token):
        body = {"content": f"secret ![x]({upload.json()['url']})"}
        answer = client.put(f"/entries/{secret}", json=body)
        assert answer.status_code == 200
    vault.revoke_all()
    return {"open": open_note, "secret": secret, "media": media}


def _raw(session, table, row_id):
    session.expire_all()
    got = session.execute(sql(f"SELECT tags FROM {table} WHERE id = :id"), {"id": row_id}).scalar()
    session.rollback()
    return got


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/tags/rename", {"old": "old", "new": "new"}),
        ("/tags/delete", {"name": "old"}),
    ],
)
def test_rename_and_delete_leave_private_items_and_say_how_many(client, session, made, path, body):
    before = _raw(session, "entries", made["secret"]), _raw(session, "media_uploads", made["media"])
    done = client.post(path, json=body)
    assert done.status_code == 200, done.text
    assert done.json()["changed"] == 1 and done.json()["skipped"] == 2
    assert (_raw(session, "entries", made["secret"]), _raw(session, "media_uploads", made["media"])) == before


def test_bulk_add_on_notes_and_library_skips_private_rows(client, session, made):
    notes = client.post("/tags/bulk", json={"ids": [made["open"], made["secret"]], "add": ["more"]})
    assert notes.status_code == 200, notes.text
    assert notes.json()["changed"] == 1 and notes.json()["skipped"] == 1
    media = client.post("/library/meta/bulk", json={"kind": "media", "ids": [made["media"]], "add": ["more"]})
    assert media.status_code == 200, media.text
    assert media.json()["skipped"] == 1 and media.json()["changed"] == 0
