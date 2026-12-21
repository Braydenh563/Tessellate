"""L-general-791: a picture released from privacy is read again (owner, 2026-12-20).

A picture flagged private while its caption or vision read ran is dropped (no
key can seal the write); when privacy is cleared the caption and the vision
read are queued again. Fake transport: the two background starters are
recorded, nothing reaches a model. No clock is read by the code under test.
"""

from __future__ import annotations

import pytest
from sqlalchemy import text

from tessellate.ai import captioning, vision_ocr
from tessellate.core import media_process

PICTURE = b"\x89PNG\r\n\x1a\n" + b"RELEASEDZ"


@pytest.fixture()
def reads(client, monkeypatch):
    token = client.post("/auth/setup", json={"password": "first-pass"}).json()["token"]
    client.headers.update({"X-Auth-Token": token})
    calls: list[tuple[str, int]] = []
    monkeypatch.setattr(captioning, "caption_in_background", lambda uid, path: calls.append(("caption", uid)))
    monkeypatch.setattr(vision_ocr, "vision_ocr_in_background", lambda uid, path: calls.append(("vision", uid)))
    media_process._ASKED.clear()
    return calls


def _picture(client) -> tuple[int, str]:
    body = client.post("/media/upload", files={"file": ("shot.png", PICTURE, "image/png")}).json()
    return body["id"], body["url"].rsplit("/", 1)[1]


def _note(client, name: str, private: bool) -> int:
    entry = client.post("/entries", json={"content": f"visit ![shot](/media/{name})"}).json()
    if private:
        made = client.post(f"/entries/{entry['id']}/privacy", json={"private": True})
        assert made.status_code == 200
    return entry["id"]


def _set_private(client, entry_id: int, private: bool) -> None:
    made = client.post(f"/entries/{entry_id}/privacy", json={"private": private})
    assert made.status_code == 200


def test_a_released_picture_queues_its_caption_and_vision_read_again(client, reads):
    upload_id, name = _picture(client)
    note = _note(client, name, private=True)
    reads.clear()  # whatever the upload itself started was dropped while it was private

    _set_private(client, note, False)

    assert ("caption", upload_id) in reads
    assert ("vision", upload_id) in reads


def test_a_picture_another_private_note_still_embeds_is_not_read(client, reads):
    upload_id, name = _picture(client)
    first = _note(client, name, private=True)
    _note(client, name, private=True)
    reads.clear()

    _set_private(client, first, False)

    assert [r for r in reads if r[1] == upload_id] == []


def test_a_picture_already_captioned_is_not_captioned_again(client, reads):
    upload_id, name = _picture(client)
    client.post(f"/media/{upload_id}/caption", json={"text": "a lab bench"})
    note = _note(client, name, private=True)
    reads.clear()

    _set_private(client, note, False)

    assert ("caption", upload_id) not in reads


def test_a_rolled_back_release_does_not_read_again(session, monkeypatch):
    """The review (2026-12-20): `_forget_after_rollback` forgot the files and the
    releases but kept the re-read, so a later commit read a picture still private."""
    from tessellate.entry import private_files

    read: list[set[int]] = []
    monkeypatch.setattr(private_files, "_read_again", lambda ids: read.append(set(ids)))
    session.execute(text("SELECT 1"))  # the release ran in a transaction (`release_media` flushes)
    session.info.setdefault(private_files._REREAD, set()).add(7)
    session.rollback()
    session.commit()

    assert read == []
    assert private_files._REREAD not in session.info


def test_a_read_still_in_flight_keeps_its_mark(client, reads, monkeypatch):
    """The review (2026-12-20): `_read_again` cleared `_ASKED` for a read still
    queued or running, so a second one was queued beside it."""
    from tessellate.core import jobs
    from tessellate.entry import private_files

    upload_id, name = _picture(client)
    note = _note(client, name, private=True)
    media_process._ASKED.update({(upload_id, "caption"), (upload_id, "vision")})
    reads.clear()
    monkeypatch.setattr(jobs, "in_flight", lambda key: key == ("caption", upload_id))
    monkeypatch.setattr(private_files.jobs, "in_flight", jobs.in_flight)

    _set_private(client, note, False)

    assert ("caption", upload_id) not in reads
    assert ("vision", upload_id) in reads
