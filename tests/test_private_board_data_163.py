"""L-whiteboard-163: a board or map made private through the note Private switch
seals what it already holds (objects, sketches, pictures), and opens it again."""

from __future__ import annotations

import sqlite3

from tessellate.core import deps, vault
from tests.test_private_board_media_789 import _background, _board, _picture
from tests.test_private_note_media_784 import CANARY, _privacy, _upload, signed_in  # noqa: F401

WORD = "BOARDCANARYQ"


def _text_object(client, board_id: int) -> int:
    made = client.post(
        "/whiteboard/objects",
        json={"board_id": board_id, "kind": "text", "x": 0, "y": 0, "width": 40, "height": 40, "data": {"content": WORD}},
    )
    assert made.status_code == 201, made.text
    return made.json()["id"]


def _raw_text(board_id: int) -> str:
    conn = sqlite3.connect(deps.get_config().db_path)
    try:
        rows = conn.execute("SELECT data FROM whiteboard_objects WHERE board_id = ?", (board_id,)).fetchall()
        rows += conn.execute("SELECT data FROM whiteboard_sketches WHERE board_id = ?", (board_id,)).fetchall()
        return "\n".join(str(r[0]) for r in rows)
    finally:
        conn.close()


def _board_with_content(client):
    upload_id, name = _upload(client)
    board = _board(client)
    _text_object(client, board)
    _picture(client, board, name)
    _background(client, board, f"/media/{name}")
    assert WORD in _raw_text(board) and name in _raw_text(board)
    return board, upload_id, name


def test_a_board_made_private_seals_its_existing_objects_and_pictures(signed_in):  # noqa: F811
    client = signed_in
    board, upload_id, name = _board_with_content(client)
    _privacy(client, board, True)
    raw = _raw_text(board)
    assert WORD not in raw and name not in raw
    conn = sqlite3.connect(deps.get_config().db_path)
    try:
        caption = conn.execute("SELECT caption FROM media_uploads WHERE id = ?", (upload_id,)).fetchone()[0]
    finally:
        conn.close()
    assert CANARY.decode() not in (caption or "")
    objects = client.get(f"/whiteboard/?board_id={board}").json()
    assert WORD in str(objects)

    _privacy(client, board, False)
    raw = _raw_text(board)
    assert WORD in raw and name in raw
    assert WORD in str(client.get(f"/whiteboard/?board_id={board}").json())


def test_a_locked_vault_refuses_to_make_a_board_private_and_changes_nothing(signed_in):  # noqa: F811
    client = signed_in
    board, _upload_id, _name = _board_with_content(client)
    vault.close()
    refused = client.post(f"/entries/{board}/privacy", json={"private": True})
    assert refused.status_code == 409, refused.text
    assert WORD in _raw_text(board)
