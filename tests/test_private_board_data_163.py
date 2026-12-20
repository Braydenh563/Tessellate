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


def test_a_copy_of_a_private_board_is_private_with_its_data_and_pictures_sealed(signed_in):  # noqa: F811
    from tests.test_private_note_media_784 import _assert_sealed

    client = signed_in
    board, upload_id, name = _board_with_content(client)
    _privacy(client, board, True)
    made = client.post(f"/whiteboard/boards/{board}/duplicate")
    assert made.status_code == 201, made.text
    copy = made.json()["id"]
    raw = _raw_text(copy)
    assert WORD not in raw and name not in raw
    assert client.get(f"/entries/{copy}").json()["is_private"] is True
    assert WORD in str(client.get(f"/whiteboard/?board_id={copy}").json())
    _assert_sealed(client, upload_id, name)


def test_a_copy_of_an_ordinary_board_stays_ordinary(signed_in):  # noqa: F811
    client = signed_in
    board, _upload_id, _name = _board_with_content(client)
    copy = client.post(f"/whiteboard/boards/{board}/duplicate").json()["id"]
    assert WORD in _raw_text(copy)
    assert client.get(f"/entries/{copy}").json()["is_private"] is False


def _item_payloads(board_id: int) -> str:
    conn = sqlite3.connect(deps.get_config().db_path)
    try:
        rows = conn.execute(
            "SELECT payload FROM audit_log WHERE entity_type IN ('whiteboard_object', 'whiteboard_sketch')"
        ).fetchall()
        return "\n".join(str(r[0]) for r in rows)
    finally:
        conn.close()


def _board_lines(board_id: int) -> list[str]:
    conn = sqlite3.connect(deps.get_config().db_path)
    try:
        return [r[0] for r in conn.execute("SELECT detail FROM audit_log WHERE entity_type='board' AND entity_id=?", (board_id,))]
    finally:
        conn.close()


def test_private_then_public_leaves_a_readable_log_and_undo_writes_plain_data(signed_in):  # noqa: F811
    client = signed_in
    board = _board(client)
    obj = _text_object(client, board)
    first = client.get("/audit?limit=1").json()[0]["id"]
    edited = client.put(
        f"/whiteboard/objects/{obj}",
        json={"board_id": board, "kind": "text", "x": 5, "y": 5, "width": 40, "height": 40, "data": {"content": WORD + "2"}},
    )
    assert edited.status_code == 200, edited.text
    lines = _board_lines(board)

    _privacy(client, board, True)
    assert WORD not in _item_payloads(board)
    assert _board_lines(board) == lines, "the Private switch must not rewrite the board's own log lines"

    _privacy(client, board, False)
    assert "mmenc1:" not in _item_payloads(board) and WORD in _item_payloads(board)
    restored = client.post(f"/whiteboard/history/{first}/restore", params={"board_id": board}, json={})
    assert restored.status_code == 200, restored.text
    assert WORD in _raw_text(board)
    assert "mmenc1:" not in _raw_text(board)


def test_a_private_duplicate_leaves_no_plaintext_in_the_database_file_or_wal(signed_in):  # noqa: F811
    client = signed_in
    board, _upload_id, _name = _board_with_content(client)
    _privacy(client, board, True)
    copy = client.post(f"/whiteboard/boards/{board}/duplicate").json()["id"]
    raw = _raw_text(copy)
    assert WORD not in raw
    db_path = deps.get_config().db_path
    for suffix in ("", "-wal"):
        path = db_path.with_name(db_path.name + suffix)
        if path.exists():
            assert WORD.encode() not in path.read_bytes(), f"plaintext in {path.name}"


def test_a_failed_make_private_leaves_no_byte_sealing_queued(signed_in, monkeypatch):  # noqa: F811
    from tessellate.core.database import Entry
    from tessellate.entry import manager_private, private_files

    client = signed_in
    board, _upload_id, name = _board_with_content(client)
    from tessellate.core import sealed_files

    def boom(*args, **kwargs):  # noqa: ANN002, ANN003, ANN202
        raise RuntimeError("fault injected after the files were queued")

    monkeypatch.setattr(manager_private, "log_action", boom)
    with vault.acting_for(client.token), deps.get_db().session() as session:
        entry = session.get(Entry, board)
        try:
            manager_private.set_private(session, entry, True)
        except RuntimeError:
            session.rollback()
        assert not session.info.get(private_files._PENDING)
    assert not sealed_files.is_sealed(deps.get_config().data_dir / "media" / name)
