"""The route that reads a whole board. What a board is (lookups, settings, layers,
background) is `entry/board_state`, which the AI's acts call too."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from tessellate.core.board_model import WhiteboardStateOut, _object_to_out
from tessellate.core.database import WhiteboardNode, WhiteboardObject, WhiteboardSketch
from tessellate.core.deps import get_session
from tessellate.entry.board_state import _board_background, _board_layers, _drop_orphan_links
from tessellate.repo import NotFound
from tessellate.repo import whiteboard as whiteboard_repo
from tessellate.repo.content import BOARDS

router = APIRouter()


@router.get("/", response_model=WhiteboardStateOut)
def get_whiteboard_state(
    board_id: int | None = None, db: Session = Depends(get_session)
) -> WhiteboardStateOut:
    #: A link to a board that is gone drew an empty board that saved nothing (L-whiteboard-111):
    #: 404 for no note or a binned one; 0 and no id are the scratch board, which has no note.
    if board_id:
        board = BOARDS.find_any(db, board_id)
        if board is None or BOARDS.is_binned(db, board):
            raise NotFound("That board is in the bin." if board else "That board could not be found.")
    else:
        board = None
    nodes = whiteboard_repo.rows_on(db, WhiteboardNode, board_id)
    sketches = whiteboard_repo.rows_on(db, WhiteboardSketch, board_id)
    objects = whiteboard_repo.rows_on(db, WhiteboardObject, board_id)
    dropped = _drop_orphan_links(db, sketches, nodes, objects)
    if dropped:
        db.commit()
        sketches = [row for row in sketches if row.id not in dropped]
    #: A card whose note is in the bin is not drawn (it opened a note nobody could see); Restore
    #: brings it back, so the row and its links stay (the orphan pass above sees every card) and
    #: only the read leaves it out (INBOX 1747, row 10).
    binned = whiteboard_repo.binned_entry_ids(db, [n.entry_id for n in nodes])
    return WhiteboardStateOut(
        nodes=[n for n in nodes if n.entry_id not in binned],
        sketches=list(sketches),
        objects=[_object_to_out(o) for o in objects],
        space=board.workspace_id if board else None,
        background=_board_background(whiteboard_repo.entry(db, board_id)) if board_id else {},
        layers=_board_layers(whiteboard_repo.entry(db, board_id)) if board_id else [],
    )
