"""The boards' own acts: which boards there are, a copy, a new name or look. The routes (`api/wb_boards`) and the chat acts both call these."""

from __future__ import annotations

from fastapi import HTTPException
from pydantic import Field
from sqlalchemy.orm import Session

from tessellate.core import deps, events
from tessellate.core.board_model import DEFAULT_BOARD_TYPE
from tessellate.core.database import Entry, WhiteboardNode, WhiteboardObject, WhiteboardSketch
from tessellate.entry import manager_private, private_board
from tessellate.entry.board_state import (
    BoardBackground, BoardLayer, BoardTypeMixin, MAX_BOARD_LAYERS, _board_background, _board_layers, _board_numbered, _board_settings,
    _board_theme, _require_board, _store_board_background, _store_board_layers, _store_board_numbered, _store_board_settings, _store_board_theme,
)
from tessellate.entry.manager import update_entry
from tessellate.entry.manager_text import apply_title, extract_title, readable_content
from tessellate.repo import whiteboard as whiteboard_repo
from tessellate.repo.content import BOARDS

#: A page of boards, and a page of board images. Both lists grow with the
#: notebook rather than with anything the app controls, which is the rule
#: `tests/test_list_endpoints_page.py` enforces. 200 because it is the number
#: every other paged list here already uses, and because a board row carries a
#: preview (up to `PREVIEW_POINTS` points): at 200 that is a response of tens
#: of kilobytes instead of one that grows forever.
BOARDS_PAGE_SIZE = 200
BOARDS_PAGE_SIZE_MAX = 1000


class BoardRename(BoardTypeMixin):
    #: A patch on the map's theme (MINDMAP_PLAN.md §13e). Only the fields
    #: sent are touched, and a field sent as `null` is a field the map stops
    #: theming: see `_store_board_theme`. Unknown fields and values outside
    #: their set are dropped by `_clean_theme` rather than refused, because
    #: this is a look, and a picker one version ahead should leave a map
    #: plainer rather than unsaveable.
    theme: dict | None = None
    #: Number the map's branches by their place in the outline, 1, 1.1, 1.2
    #: (MINDMAP_PLAN.md decision 17). `None` leaves it as it is.
    numbered: bool | None = None
    #: A patch on the board's look (decision 24). `None` leaves it as it is.
    background: BoardBackground | None = None
    #: The whole list of named layers (canvasdepth). `None` leaves them.
    layers: list[BoardLayer] | None = Field(default=None, max_length=MAX_BOARD_LAYERS)
    #: Optional since maps: `PUT` used to be rename-only and required a
    #: title, so a client changing the *layout* had to resend the name it was
    #: not touching: which is how a rename made in another tab gets silently
    #: overwritten by a stale one. `None` means "leave the title alone".
    title: str | None = Field(default=None, min_length=1, max_length=100)


def for_page(
    db: Session, type: str | None, node_counts: dict, sketch_counts: dict, object_counts: dict
) -> tuple[list[Entry | None], dict[int, tuple[str, str]]]:
    """The boards the list covers (None is the default board) and each one's type and layout."""
    # The default scratch board has no note behind it, so it has nowhere to
    # store settings and is always an ordinary board, which is why it is
    # excluded by `?type=map` rather than being special-cased into it.
    # The page is decided before any preview is built: `None` stands for the
    # default board, and every other row is an `Entry` that passed the type
    # filter. Building `BoardOut`s first and slicing afterwards would pay for
    # a preview query per board in the notebook to answer a request for
    # twenty of them.
    page_rows: list[Entry | None] = [None] if type in (None, DEFAULT_BOARD_TYPE) else []
    # `is_board` entries are included even at zero counts, see its own
    # comment on the model and on `_require_board` above: a board that is
    # currently empty (just created, or cleared back to empty) is still a
    # board, and used to vanish from this list the moment its count hit
    # zero, which read as the board having deleted itself.
    board_ids = set(node_counts) | set(sketch_counts) | set(object_counts)
    board_ids |= set(whiteboard_repo.board_note_ids(db))
    settings: dict[int, tuple[str, str]] = {}
    if board_ids:
        entries = whiteboard_repo.live_entries(db, board_ids)
        for entry in entries:
            board_type, layout = _board_settings(entry)
            # The type lives inside a JSON settings blob, so this filter is
            # Python either way (the docstring above says why); doing it here
            # rather than inside the page loop is what makes `total` the size
            # of the selection rather than of the table.
            if type is not None and board_type != type:
                continue
            settings[entry.id] = (board_type, layout)
            page_rows.append(entry)
    return page_rows, settings


def listed(db: Session) -> list[tuple[Entry, str]]:
    """The notes behind the boards on the list's first page, each with its type: what the chat acts name a board from."""
    node_counts, sketch_counts, object_counts, _links, _touched = whiteboard_repo.board_stats(db)
    page_rows, settings = for_page(db, None, node_counts, sketch_counts, object_counts)
    return [(entry, settings[entry.id][0]) for entry in page_rows[:BOARDS_PAGE_SIZE] if entry is not None]


@events.writes("board", "created")
def duplicate(db: Session, board_id: int) -> tuple[Entry, str, int, int]:
    """Copy a board: every card, sketch and object, at the same positions.

    ROADMAP.md item 8 ("managing concept maps"): creating a map works and so
    do listing and renaming, but duplicating did not exist on either side.
    It is the one that makes a map reusable, a map you have laid out is a
    template for the next one, and without this the only way to reuse a shape
    is to rebuild it card by card.

    **A card is a real note**, which is the app's own premise and the reason this is not a shallow row copy: the
    duplicate gets *new* notes with the same text, so editing a card on the
    copy cannot rewrite the original's. The alternative: pointing both boards
    at one set of notes, looks identical the moment it is made and diverges
    into data loss the first time someone edits the copy.

    Sketches and objects carry no separate identity, so those rows are copied
    as they are.
    """
    # `_require_board` validates and returns nothing, so the Entry is fetched
    # separately: the title has to come from the board note's own heading,
    # which is where a board's title lives (see `rename_board`).
    _require_board(db, board_id)
    source = deps.get_or_404(db, Entry, board_id, "That board could not be found.")
    title = extract_title(readable_content(source)) or "Untitled board"
    copy = Entry(content=f"# {title} (copy)", is_board=True)
    # A copy of a map is a map. Copying the settings blob wholesale (rather
    # than reading the two fields and writing them back) is what keeps that
    # true for every board-level setting added after this line was written.
    private_board.put_settings_text(copy, private_board.settings_text(source))
    whiteboard_repo.add_row(db, copy)  # flushed: the new board needs its id before anything can point at it
    if source.is_private:
        # A copy of a private board is private before any item lands in it, so
        # no object's text is ever flushed plain (L-whiteboard-163, the Private
        # switch's own path). A locked vault could not have read the source.
        if not manager_private.set_private(db, copy, True):
            db.rollback()
            raise HTTPException(status_code=409, detail="Unlock the app first: the encryption key isn't loaded.")

    nodes = whiteboard_repo.rows_on(db, WhiteboardNode, board_id)
    for node in nodes:
        original = whiteboard_repo.entry(db, node.entry_id)
        if original is None:
            continue  # a stale row: skip rather than copy a dangling card
        card = Entry(content=original.content, is_private=original.is_private)
        whiteboard_repo.add_row(db, card)
        whiteboard_repo.add_row(
            db,
            WhiteboardNode(
                board_id=copy.id,
                entry_id=card.id,
                x=node.x,
                y=node.y,
                z=node.z,
                width=node.width,
                height=node.height,
                comments=node.comments,
            ),
        )

    for sketch in whiteboard_repo.rows_on(db, WhiteboardSketch, board_id):
        #: With its z: a stroke stacks with the cards (WHITEBOARD_PLAN
        #: decision 43), so a copy at z 0 could go under a card it was over.
        whiteboard_repo.add_rows(
            db, [WhiteboardSketch(board_id=copy.id, data=sketch.data, x=sketch.x, y=sketch.y, z=sketch.z)]
        )

    # **The copy's tree has to point at the copy.** A row-by-row copy carries
    # `parent_id` verbatim, which would leave every node in the duplicate
    # parented to the *original's* rows: a map that looks right in the object
    # list and renders as a flat pile of roots, because the tree walk on this
    # board finds no parent of its own on it. So: copy first, then re-wire by
    # the old id → new id map, which needs the new ids and therefore a flush.
    copied_by_source: dict[int, WhiteboardObject] = {}
    sources = whiteboard_repo.rows_on(db, WhiteboardObject, board_id)
    for obj in sources:
        clone = WhiteboardObject(
            board_id=copy.id,
            kind=obj.kind,
            data=obj.data,
            x=obj.x,
            y=obj.y,
            z=obj.z,
            width=obj.width,
            height=obj.height,
        )
        whiteboard_repo.add_rows(db, [clone])
        copied_by_source[obj.id] = clone
    whiteboard_repo.flush(db)
    for obj in sources:
        if obj.parent_id is not None and obj.parent_id in copied_by_source:
            copied_by_source[obj.id].parent_id = copied_by_source[obj.parent_id].id

    if source.is_private:
        # The copy's pictures are embedded and queued now that its items exist.
        manager_private.private_files.seal(db, copy)

    # One event, not one per copied row: a duplicate is one action, and the
    # copy's own items each replay from the state recorded here.
    events.record(
        db,
        "created",
        "board",
        copy.id,
        f"copy of board {board_id}",
        payload={
            "after": {"title": f"{title} (copy)", "copied_from": board_id},
            "cards": len(nodes),
            "objects": len(sources),
        },
    )
    db.commit()
    if source.is_private:
        manager_private.scrub_private_leftovers(db)  # SEC-03, as the Private switch does
    db.refresh(copy)
    return copy, title, len(nodes), len(sources)


def _apply_board_look(db: Session, entry: Entry, body: BoardRename) -> None:
    """The board's background and named layers, each recorded as its own
    edit when it changed (split from `rename_board` to keep it readable)."""
    if body.background is not None:
        before_background = _board_background(entry)
        stored_background = _store_board_background(entry, body.background)
        if stored_background != before_background:
            events.record(
                db,
                "edited",
                "board",
                entry.id,
                "background",
                payload={"after": stored_background, "before": before_background},
            )
    if body.layers is not None:
        before_layers = _board_layers(entry)
        stored_layers = _store_board_layers(entry, body.layers)
        if stored_layers != before_layers:
            events.record(db, "edited", "board", entry.id, f"layers, {len(stored_layers)}",
                          payload={"after": {"layers": stored_layers}, "before": {"layers": before_layers}})


def rename(db: Session, board_id: int, body: BoardRename) -> tuple[Entry, str]:
    """A board's title is its underlying note's own first `#` heading line
    (`list_boards`'s own `extract_title` read, above): so renaming a board
    is the same `apply_title` edit any other note's title goes through, not
    a second stored field. The default scratch board (`board_id=None`) has
    no underlying note to rename; `board_id=0` and negative ids can't
    resolve to a real note either, so both 404 the same way a stale or
    guessed id does.

    Also where a board becomes a map and back (`type`), and where a map's
    `layout` is chosen. Every field is optional and only what was sent is
    applied: the same shape `PATCH` would have, kept as `PUT` because the
    route, the client call and this function's name already existed.
    """
    entry = BOARDS.writable(db, board_id)
    entry.is_board = True
    if body.type is not None or body.layout is not None:
        before = dict(zip(("type", "layout"), _board_settings(entry)))
        stored = _store_board_settings(entry, body.type, body.layout)
        # **Deliberately not wrapped in `@events.writes`.** A title change
        # here goes through `manager.update_entry`, which records the note's
        # own `edited` event; a write scope on this route would fold that
        # into the board's event and take the edit out of the note's history,
        # which is where a person looks for it and where its replay needs it.
        # So the board's settings, which the manager knows nothing about, get
        # their own event beside the note's rather than instead of it.
        events.record(
            db,
            "edited",
            "board",
            entry.id,
            f"{stored[0]}, {stored[1]}",
            payload={"after": dict(zip(("type", "layout"), stored)), "before": before},
        )
    if body.theme is not None:
        before_theme = _board_theme(entry)
        stored_theme = _store_board_theme(entry, body.theme)
        if stored_theme != before_theme:
            events.record(
                db,
                "edited",
                "board",
                entry.id,
                f"map theme, {len(stored_theme)} field" + ("" if len(stored_theme) == 1 else "s"),
                payload={"after": stored_theme, "before": before_theme},
            )
    if body.numbered is not None:
        before_numbered = _board_numbered(entry)
        _store_board_numbered(entry, body.numbered)
        if body.numbered != before_numbered:
            events.record(
                db,
                "edited",
                "board",
                entry.id,
                "branches numbered" if body.numbered else "branches not numbered",
                payload={"after": {"numbered": body.numbered}, "before": {"numbered": before_numbered}},
            )
    _apply_board_look(db, entry, body)
    if body.title is not None:
        title = body.title.strip()
        update_entry(db, entry, content=apply_title(entry.content, title))
    else:
        # `update_entry` commits for us; without a title change nothing else
        # would, and the settings above would be lost on session close.
        db.commit()
        title = extract_title(entry.content) or entry.content.strip()[:40] or f"Note {entry.id}"
    return entry, title
