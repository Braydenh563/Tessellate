"""A board's stored picture does not keep a card whose note was made private
(audit w-security-1222, A1): the file still showed the note's words, and
`GET /media/board-thumb/{id}` served it."""

from __future__ import annotations

import pytest

from tessellate.core import board_thumbs, deps

WEBP = b"RIFF\x1a\x00\x00\x00WEBPVP8 " + b"\x00" * 16


@pytest.fixture
def note(client):
    client.headers["X-Auth-Token"] = client.post("/auth/setup", json={"password": "testpassword123"}).json()["token"]
    return client.post("/entries", json={"content": "the plan nobody may read"}).json()["id"]


def _stored(client, board_id):
    fp = client.get(f"/whiteboard/boards/{board_id}/thumbnail/state").json()["fp"]
    put = client.put(
        f"/whiteboard/boards/{board_id}/thumbnail?fp={fp}", content=WEBP, headers={"Content-Type": "image/webp"}
    )
    assert put.status_code == 200, put.text
    assert client.get(f"/media/board-thumb/{board_id}").status_code == 200
    return fp


def _board_with(client, note, default):
    board = 0 if default else client.post("/whiteboard/boards", json={"name": "Plans"}).json()["id"]
    card = client.post("/whiteboard/nodes", json={"entry_id": note, "board_id": board or None, "x": 0, "y": 0})
    assert card.status_code in (200, 201), card.text
    return board


def _files(board):
    return board_thumbs.find(deps.get_config().data_dir, board)


@pytest.mark.parametrize("default", [False, True])
def test_making_a_note_private_drops_the_pictures_of_its_boards(client, note, default):
    board = _board_with(client, note, default)
    old = _stored(client, board)
    sent = client.post(f"/entries/{note}/privacy", json={"private": True})
    assert sent.status_code == 200
    assert _files(board) is None
    assert client.get(f"/media/board-thumb/{board}").status_code == 404
    #: A tab that drew the board before the change sends its picture after it.
    late = client.put(f"/whiteboard/boards/{board}/thumbnail?fp={old}", content=WEBP, headers={"Content-Type": "image/webp"})
    assert late.status_code == 409 and _files(board) is None
    _stored(client, board)  # one drawn now, with the card masked, is kept


def test_a_picture_left_from_before_is_not_served(client, note):
    board = _board_with(client, note, False)
    old = _stored(client, board)
    client.post(f"/entries/{note}/privacy", json={"private": True})
    board_thumbs.save(deps.get_config().data_dir, board, old, "image/webp", WEBP)
    assert client.get(f"/media/board-thumb/{board}?v={old}", headers={"If-None-Match": f'"{old}"'}).status_code == 404
    assert _files(board) is None
