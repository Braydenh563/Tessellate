"""L-general-3833: what a private space's chats are filed under is the space's own. A folder's name
was kept in one plain list for every space, and on the chat's row in clear, so both could be read
while the space was locked. A chat's quiet writes (a rename by the agent, a follow-up, a finished
action) went past the hook that seals its row."""

from __future__ import annotations

import json

import pytest

from tests.test_private_spaces_round2 import _db_text, _in, _lock, _signed_in, _space, _unlock

from tessellate.core import deps, ocr, spacelock, vault
from tessellate.core.database import Conversation, MediaUpload, Space, impersonate_workspace
from tessellate.repo import conversations as conversations_repo

WORD = "boathouse"
SEEN_FROM = ({}, _in("all"), _in("default"))


@pytest.fixture()
def signed_in(client):
    yield _signed_in(client)
    spacelock.close_all()


def _chat(client, headers, title="A chat") -> int:
    made = client.post("/conversations", json={"question": f"{WORD} question", "answer": "Yes."}, headers=headers)
    assert made.status_code == 201, made.text
    return made.json()["id"]


def _folders(client, headers) -> dict:
    return {f["name"]: f["count"] for f in client.get("/chat-folders", headers=headers).json()["folders"]}


def _settings_text() -> str:
    return "".join(p.read_text(encoding="utf-8", errors="replace") for p in deps.get_config().data_dir.glob("*.json"))


def _nothing_shows(client, space) -> None:
    _lock(client)
    for headers in (*SEEN_FROM, _in(space)):
        folders, chats = client.get("/chat-folders", headers=headers), client.get("/conversations", headers=headers)
        assert WORD not in folders.text + chats.text
    assert WORD not in _settings_text()
    assert WORD not in _db_text()


def test_a_folder_made_for_a_private_chat_is_not_read_while_locked(signed_in):
    client = signed_in
    space = _space(client)
    _unlock(client)
    chat = _chat(client, _in(space))
    headers = _in(space)
    made = client.post("/chat-folders", json={"name": f"{WORD} trips", "chat_ids": [chat]}, headers=headers)
    assert made.status_code == 201, made.text
    assert _folders(client, headers) == {f"{WORD} trips": 1}
    _nothing_shows(client, space)
    _unlock(client)
    assert _folders(client, _in(space)) == {f"{WORD} trips": 1}


def test_an_empty_folder_a_rename_and_a_delete_stay_in_the_space(signed_in):
    client = signed_in
    space = _space(client)
    _unlock(client)
    client.post("/chat-folders", json={"name": f"{WORD} one"}, headers=_in(space))
    assert _folders(client, _in(space)) == {f"{WORD} one": 0}
    assert _folders(client, _in("default")) == {}, "another space does not list it, open or not"
    client.post("/chat-folders/rename", json={"name": f"{WORD} one", "to": f"{WORD} two"}, headers=_in(space))
    _nothing_shows(client, space)
    _unlock(client)
    assert _folders(client, _in(space)) == {f"{WORD} two": 0}
    client.post("/chat-folders/delete", json={"name": f"{WORD} two"}, headers=_in(space))
    assert _folders(client, _in(space)) == {}


def test_an_ordinary_folder_is_every_spaces_as_before(signed_in):
    client = signed_in
    space = _space(client)
    client.post("/chat-folders", json={"name": "Trips"}, headers=_in("default"))
    _unlock(client)
    chat = _chat(client, _in(space))
    client.post("/chat-folders", json={"name": "trips", "chat_ids": [chat]}, headers=_in(space))
    assert _folders(client, _in(space)) == {"Trips": 1}
    _lock(client)
    assert _folders(client, _in("default")) == {"Trips": 0}


def test_a_space_turned_private_takes_its_folder_names_and_gives_them_back(signed_in):
    client = signed_in
    space = client.post("/spaces", json={"name": "Vault"}).json()["id"]
    chat = _chat(client, _in(space))
    client.post("/chat-folders", json={"name": f"{WORD} trips", "chat_ids": [chat]}, headers=_in(space))
    _unlock(client)
    done = client.put(f"/spaces/{space}/private", json={"private": True}, headers=_in(space))
    assert done.status_code == 200, done.text
    _nothing_shows(client, space)
    _unlock(client)
    done = client.put(f"/spaces/{space}/private", json={"private": False}, headers=_in(space))
    assert done.status_code == 200, done.text
    _lock(client)
    assert _folders(client, _in(space)) == {f"{WORD} trips": 1}


def test_a_quiet_write_to_a_private_chat_is_sealed(signed_in):
    client = signed_in
    space = _space(client)
    _unlock(client)
    chat_id = _chat(client, _in(space))
    session = deps.get_db().session()
    try:
        with vault.request_scope(client.headers["X-Auth-Token"]), impersonate_workspace(session, space):
            assert session.get(Space, space).is_private
            chat = session.get(Conversation, chat_id)
            turns = json.dumps([{"role": "user", "content": f"{WORD} again"}])
            conversations_repo.set_quietly(session, chat, title=f"{WORD} title", messages=turns, folder=f"{WORD} f")
            session.commit()
            session.expire_all()
            assert session.get(Conversation, chat_id).title == f"{WORD} title"
    finally:
        session.close()
    assert WORD not in _db_text()


def test_a_private_pictures_read_text_is_sealed(signed_in, monkeypatch):
    client = signed_in
    space = _space(client)
    _unlock(client)
    up = client.post("/media/upload", files={"file": ("a.png", b"\x89PNG\r\n\x1a\n", "image/png")}, data={"direct": "false"}, headers=_in(space))
    assert up.status_code == 200, up.text
    session = deps.get_db().session()
    try:
        with vault.request_scope(client.headers["X-Auth-Token"]):
            row = session.query(MediaUpload).one()
            row.ocr_text = None
            session.commit()
            monkeypatch.setattr(ocr, "extract_text", lambda _path: f"{WORD} sign")
            ocr.extract_and_store(row.id, deps.get_config().data_dir / "media" / row.filename)
            session.expire_all()
            assert row.ocr_text == f"{WORD} sign"
    finally:
        session.close()
    assert WORD not in _db_text()
