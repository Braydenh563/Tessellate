"""L-whiteboard-169: a vault key rotation carries a private board's own rows
(settings, objects, sketches) onto the new key with its text."""

from __future__ import annotations

from tests.test_private_board_data_163 import WORD, _raw_text, _text_object
from tests.test_private_board_media_789 import _board
from tests.test_private_board_settings_164 import LAYER, _listed, _raw_settings
from tests.test_private_note_media_784 import PASSWORD, _privacy, signed_in  # noqa: F401


def _layers(client, board: int, name: str):
    return client.put(f"/whiteboard/boards/{board}", json={"layers": [{"id": "l1", "name": name}]})


def test_a_private_boards_rows_open_after_a_key_rotation(signed_in):  # noqa: F811
    client = signed_in
    board = _board(client)
    assert _layers(client, board, LAYER).status_code == 200
    _text_object(client, board)
    _privacy(client, board, True)
    sealed_before = (_raw_settings(board), _raw_text(board))

    rotated = client.post("/auth/rotate-vault-key", json={"current_password": PASSWORD})
    assert rotated.status_code == 200, rotated.text
    client.headers.update({"X-Auth-Token": rotated.json()["token"]})

    assert _raw_settings(board) != sealed_before[0] and LAYER not in _raw_settings(board)  # new ciphertext, still sealed
    assert _raw_text(board) != sealed_before[1]
    assert _listed(client, board)["layers"][0]["name"] == LAYER
    assert WORD in client.get("/whiteboard/", params={"board_id": board}).text
    assert _layers(client, board, LAYER + "2").status_code == 200  # a write no longer trips on the old key

    _privacy(client, board, False)
    assert LAYER + "2" in _raw_settings(board)


def test_every_sealed_column_is_named_by_one_key_table():
    """The re-key walks single-key tables: a sealed column on any other shape would be skipped silently."""
    from tessellate.core.database_base import Base, SealedText

    skipped = [
        f"{table.name}.{column.name}"
        for table in Base.metadata.sorted_tables
        for column in table.columns
        if isinstance(column.type, SealedText) and len(table.primary_key.columns) != 1
    ]
    assert skipped == []
