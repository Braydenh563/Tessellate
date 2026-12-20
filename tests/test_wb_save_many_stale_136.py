"""Source text: the routes run through the test client; the last test reads the client's catch, which no pytest browser runs.

L-whiteboard-136: a save-many racing a delete or an undo answers 404 with the
object path's words for a sketch and a card too, never a 500, and the person
is told the board was read again."""

from __future__ import annotations

from sqlalchemy import delete

from tessellate.core.database import WhiteboardNode, WhiteboardSketch
from tests._app_js import frontend_text


def _board(client) -> int:
    return client.post("/whiteboard/boards", json={"name": "Stale board", "type": "board"}).json()["id"]


def _lose(db, model, row_id) -> None:
    # The row goes without the session being told, as another request's delete would leave it.
    db.execute(delete(model).where(model.id == row_id).execution_options(synchronize_session=False))


def test_a_sketch_deleted_under_a_save_many_is_a_404(ai_client, monkeypatch):
    from tessellate.api import wb_items

    board = _board(ai_client)
    body = {"board_id": board, "data": "{}", "x": 0, "y": 0, "z": 0}
    made = ai_client.post("/whiteboard/sketches", json=body)
    assert made.status_code in (200, 201), made.text
    real = wb_items._save_sketch

    def lose_then_save(db, sketch, payload):
        _lose(db, WhiteboardSketch, sketch.id)
        real(db, sketch, payload)

    monkeypatch.setattr(wb_items, "_save_sketch", lose_then_save)
    out = ai_client.put("/whiteboard/items/save-many", json={"sketches": [{**body, "id": made.json()["id"], "x": 40}]})
    assert out.status_code == 404, out.text
    assert out.json()["detail"] == "That item could not be found."


def test_a_card_deleted_under_a_save_many_is_a_404(ai_client, monkeypatch):
    from tessellate.api import wb_items

    board = _board(ai_client)
    note = ai_client.post("/entries", json={"content": "A card's note"}).json()["id"]
    body = {"entry_id": note, "board_id": board, "x": 0, "y": 0, "z": 0}
    made = ai_client.post("/whiteboard/nodes", json=body)
    assert made.status_code in (200, 201), made.text
    real = wb_items._save_node

    def lose_then_save(db, node, payload):
        _lose(db, WhiteboardNode, node.id)
        real(db, node, payload)

    monkeypatch.setattr(wb_items, "_save_node", lose_then_save)
    out = ai_client.put("/whiteboard/items/save-many", json={"nodes": [{**body, "id": made.json()["id"], "x": 40}]})
    assert out.status_code == 404, out.text


def test_the_client_says_the_board_was_read_again():
    caught = frontend_text("whiteboard-items.js")
    caught = caught[caught.index("a selection is stale: reloading the board") :][:900]
    assert "await fetchWhiteboardState.afterStaleSave();" in caught
    boards = frontend_text("whiteboard-boards.js")
    again = boards[boards.index("fetchWhiteboardState.afterStaleSave = async () =>") :][:200]
    assert again.index("await fetchWhiteboardState();") < again.index('toast(WB_STALE_SAVE_NOTE, "info")')
    assert "const WB_STALE_SAVE_NOTE = " in boards
