"""L-whiteboard-111: the board state route answers 404 for an id that is not a live board.

The deep audit (2026-12-12) opened #/library/board/9999: GET /whiteboard/?board_id=9999 answered 200
with empty lists, so the page drew an empty board that could be drawn on and saved nothing. A note
that is not yet a board still opens (any note can become one), and the scratch board (no id, or 0)
still answers.
"""

from __future__ import annotations


def test_an_unknown_board_is_404(client):
    res = client.get("/whiteboard/?board_id=999999")
    assert res.status_code == 404, res.text
    assert "could not be found" in res.json()["detail"]


def test_a_binned_board_is_404(client):
    board = client.post("/whiteboard/boards", json={"name": "Gone soon", "type": "board"}).json()
    assert client.get(f"/whiteboard/?board_id={board['id']}").status_code == 200
    gone = client.delete(f"/entries/{board['id']}")
    assert gone.status_code in (200, 204)
    res = client.get(f"/whiteboard/?board_id={board['id']}")
    assert res.status_code == 404, res.text
    assert "bin" in res.json()["detail"]


def test_a_plain_note_and_the_scratch_board_still_open(client):
    note = client.post("/entries", json={"content": "A note to draw on"}).json()
    assert client.get(f"/whiteboard/?board_id={note['id']}").status_code == 200
    assert client.get("/whiteboard/").status_code == 200
    assert client.get("/whiteboard/?board_id=0").status_code == 200
