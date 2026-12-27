"""Boards and notes kept as real rows, and one question read off them by the table reader (L-chat-7400)."""

from __future__ import annotations

import datetime as dt

from tessellate.ai import query_answer, query_say
from tessellate.core.database import Entry
from tessellate.core.database_models_more import WhiteboardObject


def add_boards(session, rows: list[dict]) -> None:
    """Each `{title, kind, created_at, updated_at, items}` as a saved board with that many things on it."""
    for row in rows:
        settings = '{"type": "map"}' if row["kind"] == "map" else None
        board = Entry(content=row["title"], is_board=True, board_settings=settings, created_at=row["created_at"], updated_at=row["updated_at"])
        session.add(board)
        session.flush()
        session.add_all(WhiteboardObject(board_id=board.id, kind="shape", data="{}", x=40.0 * i, y=0.0, width=30.0, height=30.0,
                                         created_at=row["updated_at"], updated_at=row["updated_at"]) for i in range(row["items"]))
    session.commit()


def answered(session, question: str, now: dt.datetime) -> str:
    """The table reader's own words for the question, "" where it gives way."""
    said = query_answer.answer(question, session, now)
    return said.text if isinstance(said, query_say.Said) else ""
