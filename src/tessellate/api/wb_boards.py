"""The boards' own routes: list, images, create, duplicate, rename.

Moved whole from `routes_whiteboard.py` (audit AR3, gods-2): the code is unchanged, and
`routes_whiteboard` re-exports every name here that anything reads. Imports run one way,
down the layer list in `routes_whiteboard.py`'s docstring, never back to `routes_whiteboard`.
"""

from __future__ import annotations

import json
import re

from tessellate.repo import whiteboard as whiteboard_repo
from tessellate.repo.content import BOARDS
from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from tessellate.core.database import Entry
from sqlalchemy.orm import Session
from tessellate.entry import boards
from tessellate.entry.boards import BOARDS_PAGE_SIZE, BOARDS_PAGE_SIZE_MAX, BoardRename
from tessellate.entry.manager_text import extract_title
from tessellate.core import companion_events, deps, events
from tessellate.core.deps import get_session
from tessellate.api import paging
from tessellate.core.board_model import BOARD_TYPES
from tessellate.entry.board_state import (
    BoardCreate, BoardOut, _board_background, _board_layers, _board_settings, _store_board_settings,
)
from tessellate.api.wb_preview import _preview_fields

router = APIRouter()


@router.get("/boards", response_model=list[BoardOut])
def list_boards(
    response: Response,
    type: str | None = None,
    limit: int = Query(default=BOARDS_PAGE_SIZE, ge=1, le=BOARDS_PAGE_SIZE_MAX),
    offset: int = Query(default=0, ge=0),
    cursor: str | None = paging.cursor_param(),
    db: Session = Depends(get_session),
) -> list[BoardOut]:
    """Boards actually in use, not, as the client used to build this list
    itself, every note in the notebook.

    Reported directly: "the different board options confuse me." The cause
    wasn't a bug so much as a design choice nobody had reckoned with yet, a
    board being *just a note* (this file's own opening comment) is right for
    the data model, but the picker took that literally and listed every
    single note as a "board", the vast majority of which had never been used
    as one. A notebook with 50 notes had a 50-item "Switch board" dropdown
    with no way to tell which one, if any, was actually a board someone had
    drawn on. This lists only notes with at least one card or sketch on them,
    plus the always-present default board.

    `?type=map` (or `board`) narrows it to one kind, the Library's Maps
    chip. Filtered in Python rather than in SQL because a board's type lives
    inside a JSON settings blob (`board_settings`), and because this
    function already materialises every board to build its preview: the list
    is tens of rows long, not thousands. An unknown value returns nothing
    rather than everything: a filter that silently ignores itself reads as
    "you have no maps" only after the user has read every row.

    **Paged.** `limit`, `offset` and an `X-Total-Count` counted over the same
    type filter as the page, so a caller that wants every board asks for the
    next page until it has them all (`apiPagedList` in the frontend). The
    default board is row one of page one and is counted like any other. The
    order is the default board, then entry id ascending, which is the order
    this list already came back in; the tiebreaker matters more here than
    elsewhere, because two boards created in the same second would otherwise
    be free to swap places between two pages and hide one of themselves.

    The page boundary is also where the cost is: `_preview_fields` is a query
    per board, and it now runs for the rows in the page rather than for every
    board in the notebook.
    """
    offset = paging.start(cursor, offset)
    if type is not None and type not in BOARD_TYPES:
        raise HTTPException(
            status_code=422,
            detail="Pick one of these board types: " + ", ".join(sorted(BOARD_TYPES)) + ".",
        )
    node_counts, sketch_counts, object_counts, link_counts, touched = whiteboard_repo.board_stats(db)
    default_nodes, default_sketches, default_links, default_objects = whiteboard_repo.counts_on(db, None)
    page_rows, settings = boards.for_page(db, type, node_counts, sketch_counts, object_counts)
    response.headers["X-Total-Count"] = str(len(page_rows))
    paging.finish(response, offset, limit, len(page_rows))
    out = []
    page = page_rows[offset:offset + limit]
    stamps = whiteboard_repo.preview_stamps(db, page)
    for entry in page:
        if entry is None:
            # The default scratch board has no note behind it, so it has
            # nowhere to store settings and is always an ordinary board, which
            # is why it is excluded by `?type=map` rather than special-cased
            # into it.
            out.append(
                BoardOut(
                    id=None,
                    title="Default board",
                    node_count=default_nodes,
                    sketch_count=default_sketches,
                    link_count=default_links,
                    object_count=default_objects,
                    updated_at=touched.get(None),
                    **_preview_fields(db, None, stamps[None]),
                )
            )
            continue
        board_type, layout = settings[entry.id]
        title = extract_title(entry.content) or entry.content.strip()[:40] or f"Note {entry.id}"
        out.append(
            BoardOut(
                id=entry.id,
                title=title,
                node_count=node_counts.get(entry.id, 0),
                sketch_count=sketch_counts.get(entry.id, 0),
                link_count=link_counts.get(entry.id, 0),
                object_count=object_counts.get(entry.id, 0),
                updated_at=max(
                    (t for t in (entry.updated_at, touched.get(entry.id)) if t is not None),
                    default=None,
                ),
                type=board_type,
                layout=layout,
                background=_board_background(entry),
                layers=_board_layers(entry),
                **_preview_fields(db, entry.id, stamps[entry.id]),
            )
        )
    return out


class BoardImageOut(BaseModel):
    id: int
    board_id: int | None
    board_title: str
    url: str


@router.get("/images", response_model=list[BoardImageOut])
def list_images(
    response: Response,
    limit: int = Query(default=BOARDS_PAGE_SIZE, ge=1, le=BOARDS_PAGE_SIZE_MAX),
    offset: int = Query(default=0, ge=0),
    cursor: str | None = paging.cursor_param(),
    db: Session = Depends(get_session),
) -> list[BoardImageOut]:
    """A page of the image objects across every board, asked for directly
    ("what about uploaded images" in the Library). Whiteboard images already
    have a real row (`WhiteboardObject`, unlike an image pasted into a note's
    own markdown, which has none, see ROADMAP item 20a for that still-open
    gap), so this is a flat query, not new plumbing.

    **Superseded in the Library by `/media`**, which lists every uploaded
    file rather than only the ones that happen to be on a board, so nothing
    in `frontend/js/*.js` names this any more (INBOX 261, found by
    `scratchpad/probe_dead_routes.py`). Kept as the board-scoped view, which
    `/media` does not offer; this paragraph is here so the next scan does not
    re-open the question.

    **Paged**, with `X-Total-Count` over the same selection as the page and
    the row id as the order, which is also the tiebreaker two rows created in
    the same second need to stop them swapping places between pages.

    The one thing worth knowing about the shape below: the "does this row
    actually carry a url" test cannot be a SQL filter, because the url is a
    key inside a JSON blob. So the ids and blobs are read first and filtered
    in Python, and the page is taken from *that* list. Counting every image
    row instead and skipping the empty ones per page would make
    `X-Total-Count` bigger than the number of rows a caller can ever collect,
    and `apiPagedList` walks until it has that many: it would never stop.
    """
    offset = paging.start(cursor, offset)
    rows = whiteboard_repo.image_rows(db)
    usable = []
    for obj_id, board_id, data in rows:
        try:
            url = json.loads(data).get("url")
        except (TypeError, ValueError):
            url = None
        if url:
            usable.append((obj_id, board_id, url))
    response.headers["X-Total-Count"] = str(len(usable))
    paging.finish(response, offset, limit, len(usable))
    page = usable[offset:offset + limit]
    if not page:
        return []
    board_ids = {board_id for _, board_id, _ in page if board_id is not None}
    titles: dict[int | None, str] = {None: "Default board"}
    if board_ids:
        for entry in whiteboard_repo.live_entries(db, board_ids):
            titles[entry.id] = extract_title(entry.content) or entry.content.strip()[:40] or f"Note {entry.id}"
    return [
        BoardImageOut(
            id=obj_id,
            board_id=board_id,
            board_title=titles.get(board_id, f"Note {board_id}"),
            url=url,
        )
        for obj_id, board_id, url in page
    ]


@router.post("/boards", response_model=BoardOut, status_code=201)
@events.writes("board", "created")
def create_board(body: BoardCreate, db: Session = Depends(get_session)) -> BoardOut:
    """A fresh, empty board, a plain note whose whole job is to be one.

    Named directly (`# {name}` as its first line, the same heading convention
    every note's own title already reads), rather than the previous only way
    in: create an ordinary note somewhere else first, then find it again in a
    dropdown that listed the entire notebook.
    """
    name = body.name.strip()
    entry = Entry(content=f"# {name}", is_board=True)
    # Written before the first commit rather than in a second UPDATE after
    # it: a map created as a board and turned into one a moment later is a
    # window in which the Library, the board list and any other reader see it
    # as an ordinary whiteboard.
    board_type, layout = _store_board_settings(entry, body.type, body.layout)
    whiteboard_repo.add_row(db, entry)  # flushed so the event can name the board's id
    # This route builds the note itself rather than going through
    # `manager.create_entry`, so without this line a board was the one thing
    # in the app that could appear with nothing anywhere saying it had.
    events.record(
        db,
        "created",
        "board",
        entry.id,
        name[:80],
        payload={"after": {"title": name, "type": board_type, "layout": layout}},
    )
    db.commit()
    db.refresh(entry)
    companion_events.record("board_made")
    return BoardOut(
        id=entry.id,
        title=name,
        node_count=0,
        sketch_count=0,
        type=board_type,
        layout=layout,
    )


@router.post("/boards/{board_id}/duplicate", response_model=BoardOut, status_code=201)
def duplicate_board(board_id: int, db: Session = Depends(get_session)) -> BoardOut:
    """Copy a board: every card, sketch and object (`entry/boards.duplicate`)."""
    copy, title, cards, objects = boards.duplicate(db, board_id)
    board_type, layout = _board_settings(copy)
    return BoardOut(
        id=copy.id,
        title=f"{title} (copy)",
        node_count=cards,
        sketch_count=0,
        object_count=objects,
        type=board_type,
        layout=layout,
        **_preview_fields(db, copy.id),
    )


@router.put("/boards/{board_id}", response_model=BoardOut)
def rename_board(board_id: int, body: BoardRename, db: Session = Depends(get_session)) -> BoardOut:
    """A board's title, type, layout and look (`entry/boards.rename`); only what was sent changes."""
    entry, title = boards.rename(db, board_id, body)
    board_type, layout = _board_settings(entry)
    node_count, sketch_count, object_count, link_count = whiteboard_repo.counts_on(db, board_id)
    return BoardOut(
        id=board_id,
        title=title,
        node_count=node_count,
        sketch_count=sketch_count,
        link_count=link_count,
        object_count=object_count,
        type=board_type,
        layout=layout,
        background=_board_background(entry),
        layers=_board_layers(entry),
        **_preview_fields(db, board_id),
    )


#: The kinds of board object whose `content` is words a name can come from:
#: a map's topics, a frame's title, a text box, a sticky.
_NAMED_KINDS = ("topic", "frame", "text", "sticky")
#: What a new map's centre topic reads until it is typed over: not a word to name it from.
_DEFAULT_NAME = re.compile(r"untitled (map|board)( \d+)?", re.IGNORECASE)


def _board_words(db: Session, board_id: int) -> str:
    """What is written on a board, a map's centre topic first: the text a name
    is taken from. Pinned cards add their notes' titles; a private or binned
    note's never (its words, title included, stay out of a name the model sees)."""
    rows = whiteboard_repo.objects_of_kinds(db, board_id, _NAMED_KINDS)
    rows = sorted(rows, key=lambda o: (o.parent_id is not None, o.kind != "topic", o.kind != "frame", o.z or 0, o.id))
    lines = []
    for obj in rows:
        try:
            content = (json.loads(obj.data or "{}") or {}).get("content")
        except ValueError:
            continue
        if isinstance(content, str) and content.strip() and not _DEFAULT_NAME.fullmatch(content.strip()):
            lines.append(content.strip())
    for entry in whiteboard_repo.entries(db, [node.entry_id for node in whiteboard_repo.board_nodes(db, board_id)]):
        if entry.is_private or entry.is_deleted:
            continue
        title = extract_title(entry.content or "")
        if title:
            lines.append(title)
    return "\n".join(lines)


#: How long a board name waits for the model before the board's own words are cut instead.
_TITLE_SECONDS = 20.0


@router.post("/boards/{board_id}/suggest-title")
def suggest_board_title(board_id: int, db: Session = Depends(get_session)) -> dict:
    """A name for this board or map, on request (L280), as a document's is
    (`routes_documents.suggest_document_title`): the model writes it when one
    runs, else the board's own words are cut to a title. Nothing is saved:
    the client renames through the same undoable path as Rename."""
    from tessellate.ai import composer_voice, librarian
    from tessellate.ai.ollama_client import OllamaError

    BOARDS.writable(db, board_id)
    text = _board_words(db, board_id)
    if not text:
        raise HTTPException(status_code=422, detail="There is nothing on this board to name it from yet.")
    if deps.get_ollama().is_running():
        from tessellate.core import jobs

        flight = jobs.future("board title", librarian.generate_title, text[:4000], deps.get_model_manager(), deps.get_ollama())
        try:
            title = flight.result(timeout=_TITLE_SECONDS)
        except (OllamaError, TimeoutError):
            title = ""
        if title:
            return {"title": title, "by": "model"}
    title = composer_voice.title_for(text)
    if not title:
        raise HTTPException(status_code=422, detail="There is no sentence here to take a name from yet.")
    return {"title": title, "by": "composer"}
