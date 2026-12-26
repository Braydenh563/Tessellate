"""L-general-795: a commit of N objects on a private board looks the board up once, not once per object."""

from __future__ import annotations

import gc
import json

from sqlalchemy import event

from tessellate.core import crypto, vault
from tessellate.core.database import Entry, WhiteboardObject


def test_twelve_objects_on_a_private_board_load_the_board_once(session):
    vault.set_key(crypto.new_dek())
    board = Entry(content="private board", is_private=True)
    session.add(board)
    session.commit()
    board_id = board.id
    session.expunge_all()
    del board
    gc.collect()
    objs = [
        WhiteboardObject(board_id=board_id, kind="text", data=json.dumps({"content": f"t{i}"}))
        for i in range(12)
    ]
    session.add_all(objs)
    selects: list[str] = []

    def count(conn, cursor, statement, params, context, executemany):  # noqa: ANN001
        if statement.lstrip().upper().startswith("SELECT") and "FROM entries" in statement:
            selects.append(statement)

    engine = session.get_bind()
    event.listen(engine, "before_cursor_execute", count)
    try:
        session.commit()
    finally:
        event.remove(engine, "before_cursor_execute", count)
    # The seal: one column read per board (not a full row per object); `note_private` may add its own, and the search
    # index reads the board once for its own words (search/index.py `_boards_touched_by_objects`): 13 before the fix.
    privacy = [s for s in selects if s.lstrip().startswith("SELECT entries.is_private")]
    assert len(privacy) <= 2, f"{len(privacy)} privacy lookups for 12 objects"
    assert len(selects) <= 3
    # Still sealed: the stored column is not the plain text.
    raw = (
        session.connection().exec_driver_sql("select data from whiteboard_objects limit 1").scalar()
    )
    assert crypto.is_encrypted(raw)
