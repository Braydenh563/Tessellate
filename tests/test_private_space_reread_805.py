"""L-general-805: a private space made ordinary has its pictures read again.

A private space's picture gets no caption and no vision read (the background
has no key, SECURITY.md T10). Made ordinary ("Make them ordinary"), or deleted
into an ordinary space, its pictures are written back plain, and the caption
and vision read are queued after the commit, as a note's release does
(L-general-791). "Keep it private" releases nothing and queues nothing. Fake
transport: the background starters are recorded, nothing reaches a model.
"""

from __future__ import annotations

import pytest

from tessellate.ai import captioning, vision_ocr
from tessellate.core import media_process, spacelock

from tests.test_private_space_files import _h, _png, _space, _unlock


@pytest.fixture()
def reads(client, monkeypatch):
    spacelock.close_all()
    token = client.post("/auth/setup", json={"password": "first-pass"}).json()["token"]
    client.headers.update({"X-Auth-Token": token})
    calls: list[tuple[str, int]] = []
    monkeypatch.setattr(captioning, "caption_in_background", lambda uid, path: calls.append(("caption", uid)))
    monkeypatch.setattr(vision_ocr, "vision_ocr_in_background", lambda uid, path: calls.append(("vision", uid)))
    media_process._ASKED.clear()
    yield calls
    spacelock.close_all()


def _private_picture(client) -> tuple[str, int]:
    space = _space(client)
    _unlock(client)
    up = client.post("/media/upload", files={"file": ("p.png", _png(), "image/png")}, headers=_h(space))
    assert up.status_code == 200, up.text
    return space, up.json()["id"]


def test_a_space_made_ordinary_queues_its_pictures_to_be_read(client, reads):
    space, upload_id = _private_picture(client)
    assert ("caption", upload_id) not in reads  # private: no model reads it

    off = client.put(f"/spaces/{space}/private", json={"private": False, "keep_private": False})
    assert off.status_code == 200, off.text

    assert ("caption", upload_id) in reads
    assert ("vision", upload_id) in reads


def test_keep_it_private_queues_nothing(client, reads):
    space, upload_id = _private_picture(client)

    off = client.put(f"/spaces/{space}/private", json={"private": False, "keep_private": True})
    assert off.status_code == 200, off.text

    assert ("caption", upload_id) not in reads


def test_a_private_space_deleted_into_an_ordinary_one_queues_its_pictures(client, reads):
    space, upload_id = _private_picture(client)

    gone = client.delete(f"/spaces/{space}", params={"move_to": "default"})
    assert gone.status_code in (200, 204), gone.text

    assert ("caption", upload_id) in reads
    assert ("vision", upload_id) in reads
