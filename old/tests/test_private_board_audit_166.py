"""L-whiteboard-166: a private board's logged settings (layer names, the
background's file) are sealed with it, opened with it, and follow a new key."""

from __future__ import annotations

import sqlite3

from tessellate.core import deps
from tests.test_private_board_media_789 import _board
from tests.test_private_board_settings_164 import LAYER, _style
from tests.test_private_note_media_784 import _privacy, _upload, signed_in  # noqa: F401


def _logged(board_id: int) -> str:
    """Every audit row naming the board, as the file holds it."""
    conn = sqlite3.connect(deps.get_config().db_path)
    try:
        rows = conn.execute(
            "SELECT COALESCE(detail, '') || ' ' || COALESCE(payload, '') FROM audit_log WHERE entity_type = 'board' AND entity_id = ?",
            (board_id,),
        ).fetchall()
    finally:
        conn.close()
    return "\n".join(str(r[0]) for r in rows)


def test_making_a_board_private_seals_its_logged_settings(signed_in):  # noqa: F811
    client = signed_in
    _upload_id, name = _upload(client)
    board = _board(client)
    _style(client, board, name)
    assert LAYER in _logged(board) and name in _logged(board)

    _privacy(client, board, True)
    held = _logged(board)
    assert LAYER not in held and name not in held

    _privacy(client, board, False)
    held = _logged(board)
    assert LAYER in held and name in held  # opened with the board, as its items' states are


def test_a_write_while_private_logs_no_settings(signed_in):  # noqa: F811
    client = signed_in
    _upload_id, name = _upload(client)
    board = _board(client)
    _privacy(client, board, True)
    _style(client, board, name)
    held = _logged(board)
    assert LAYER not in held and name not in held


def test_the_sealed_log_follows_a_new_vault_key(signed_in):  # noqa: F811
    """The re-key pass moves a sealed side onto the new key. Through the
    function, not the route: a rotation does not yet re-key a private board's
    own rows (L-whiteboard-169), so the route cannot be followed to the end."""
    import json

    from tessellate.core import crypto, vault
    from tessellate.core.database_models_more import AuditLog
    from tessellate.entry import manager_private

    client = signed_in
    board = _board(client)
    done = client.put(f"/whiteboard/boards/{board}", json={"layers": [{"id": "l1", "name": LAYER}]})
    assert done.status_code == 200, done.text
    _privacy(client, board, True)
    new_key = crypto.new_dek()
    with vault.request_scope(client.token), deps.get_db().session() as session:
        manager_private.rekey_private_extras(session, vault.key(), new_key)
        sides = [
            side["sealed"]
            for row in session.query(AuditLog).filter(AuditLog.entity_type == "board", AuditLog.entity_id == board)
            for side in (row.payload or {}).values()
            if isinstance(side, dict) and "sealed" in side
        ]
        session.rollback()
    assert sides and any(LAYER in json.dumps(json.loads(crypto.decrypt(new_key, cipher))) for cipher in sides)
