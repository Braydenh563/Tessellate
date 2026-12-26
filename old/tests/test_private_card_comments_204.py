"""L-whiteboard-204: a card's comment thread is sealed in place when its note
or its board turns private (L-general-1105: seal, never blank). Every reader
still sees the words while the vault is open; the table, the board's log and
a key rotation never hold them in the clear."""

from __future__ import annotations

import sqlite3

from tessellate.core import deps
from tests.test_private_board_media_789 import _board
from tests.test_private_note_media_784 import PASSWORD, _privacy, signed_in  # noqa: F401

WORD = "CARDTHREADQZ"


def _card(client, board_id: int) -> tuple[int, int]:
    note = client.post("/entries", json={"content": "a card"}).json()["id"]
    made = client.post("/whiteboard/nodes", json={"entry_id": note, "board_id": board_id, "x": 0, "y": 0})
    assert made.status_code == 200, made.text
    node = made.json()["id"]
    put = client.put(f"/whiteboard/nodes/{node}", json={"entry_id": note, "board_id": board_id, "x": 0, "y": 0,
                                                        "comments": [{"id": "c1", "text": f"{WORD} says", "at": "t"}]})
    assert put.status_code == 200, put.text
    return note, node


def _raw(sql: str, *args) -> str:
    conn = sqlite3.connect(deps.get_config().db_path)
    try:
        return "\n".join(str(r[0]) for r in conn.execute(sql, args).fetchall())
    finally:
        conn.close()


def _stored(node: int) -> str:
    return _raw("SELECT comments FROM whiteboard_nodes WHERE id = ?", node)


def _logged(node: int) -> str:
    return _raw("SELECT payload FROM audit_log WHERE entity_type = 'whiteboard_node' AND entity_id = ?", node)


def _shown(client, board: int) -> str:
    return str(client.get(f"/whiteboard/?board_id={board}").json())


def test_the_cards_note_turning_private_seals_its_thread_and_opens_it_again(signed_in):  # noqa: F811
    client = signed_in
    board = _board(client)
    note, node = _card(client, board)
    assert WORD in _stored(node) and WORD in _logged(node)
    _privacy(client, note, True)
    assert WORD not in _stored(node) and WORD not in _logged(node)
    assert WORD in _shown(client, board)
    _privacy(client, note, False)
    assert WORD in _stored(node) and WORD in _logged(node)
    assert WORD in _shown(client, board)


def test_a_thread_written_on_a_private_card_goes_in_sealed(signed_in):  # noqa: F811
    client = signed_in
    board = _board(client)
    note = client.post("/entries", json={"content": "a card"}).json()["id"]
    _privacy(client, note, True)
    made = client.post("/whiteboard/nodes", json={"entry_id": note, "board_id": board, "x": 0, "y": 0,
                                                  "comments": [{"id": "c1", "text": f"{WORD} new", "at": "t"}]})
    assert made.status_code == 200, made.text
    node = made.json()["id"]
    assert WORD not in _stored(node) and WORD not in _logged(node)
    assert WORD in _shown(client, board)


def test_the_board_turning_private_seals_every_cards_thread(signed_in):  # noqa: F811
    client = signed_in
    board = _board(client)
    _note, node = _card(client, board)
    _privacy(client, board, True)
    assert WORD not in _stored(node) and WORD not in _logged(node)
    assert WORD in _shown(client, board)
    _privacy(client, board, False)
    assert WORD in _stored(node)
    assert WORD in _shown(client, board)


def test_board_history_reads_a_sealed_thread(signed_in):  # noqa: F811
    client = signed_in
    board = _board(client)
    note, _node = _card(client, board)
    _privacy(client, note, True)
    newest = client.get(f"/whiteboard/history?board_id={board}").json()["moments"][0]["id"]
    past = client.get(f"/whiteboard/history/{newest}?board_id={board}")
    assert past.status_code == 200, past.text
    assert [c["text"] for n in past.json()["nodes"] for c in (n.get("comments") or [])] == [f"{WORD} says"]


def test_a_key_rotation_keeps_a_sealed_thread_readable(signed_in):  # noqa: F811
    client = signed_in
    board = _board(client)
    note, node = _card(client, board)
    _privacy(client, note, True)
    before = _stored(node)
    rotated = client.post("/auth/rotate-vault-key", json={"current_password": PASSWORD})
    assert rotated.status_code == 200, rotated.text
    client.headers.update({"X-Auth-Token": rotated.json()["token"]})
    assert _stored(node) != before and WORD not in _stored(node)
    assert WORD in _shown(client, board)
