"""The board's object library (WHITEBOARD_PLAN decision 25; INBOX 557c, 558).

The owner: "an object or elements library would be really good like with what
draw.io has", and "the ability to save custom elements and stuff as well". A
library item is a reusable thing for a board or a map:

- `element`: a saved selection (shapes, text, stickies, frames, pictures and
  the links between them), positioned from its box's top left corner;
- `shape`: one drawn path kept as a shape, which scales and takes text;
- `style` and `palette`: a look to apply, and up to sixteen colours;
- `preset`: a sticky or text box with its look and words;
- `branch`: a mind map branch, `{text, data, children}` all the way down;
- `template`: a whole board or map, its settings and its content.

**Built-in sets are files, not rows** (`frontend/board-library/*.json`,
built by `scripts/build_board_library.py`): the client reads them as static
files and `entry/board_builtins` reads the same files to place one, so an upgrade can
improve a set without a migration. Built-ins are addressed `"<set>/<key>"`;
their favourite and recent marks are rows of `board_library_marks`.

**Placing makes independent copies** (decision 25): ordinary rows on the
board, each remembering `library_ref {id, version}` in its data, never
following a later edit. One placement is one transaction and one event.

Nothing here fetches anything: a picture in a payload is this notebook's own
`/media/` upload (`MEDIA_URL_RE`), and an import drops any it does not have.
"""

from __future__ import annotations

import json
import logging
import math
import re
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.api.downloads import attachment_headers
from tessellate.core.safe_filename import safe_filename
from tessellate.core.board_model import DEFAULT_MAP_LAYOUT, PDF_PAGE_URL_RE
from tessellate.api.routes_whiteboard import (
    BOARD_BG_COLOR_RE,
    BOARD_LAYOUTS,
    MEDIA_URL_RE,
    WhiteboardObjectBase,
    WhiteboardObjectData,
    WhiteboardSketchIn,
    _require_board,
    _require_object_data,
    _board_settings,
    _on_current_layer,
    _object_to_out,
    _store_board_background,
    _store_board_settings,
    _store_board_theme,
    BoardBackground,
)
from tessellate.core.events import object_state as _object_state, sketch_state as _sketch_state
from tessellate.core import deps, events, undo_bin
from tessellate.repo import board_library as repo_bl
from tessellate.core.database import (
    BoardLibrary,
    BoardLibraryItem,
    Entry,
    WhiteboardObject,
    WhiteboardSketch,
    utcnow,
)
from tessellate.api import bounds
from tessellate.core.deps import get_session
from tessellate.entry import board_place
from tessellate.entry.board_builtins import _shape_sets, _builtin, _builtin_set_names, _builtin_matches
from tessellate.entry.board_place import _fail, PlaceBody, _resolve, _place_element, _place_branch

router = APIRouter(tags=["board-library"])


ITEM_KINDS = ("element", "shape", "style", "palette", "preset", "branch", "template")
#: The code editor's snippets (INBOX 788, `routes_code_snippets.py`) are rows
#: of this table too, but not a board's: kept out of `ITEM_KINDS`, out of the
#: board's listing unless asked by kind, and out of a library's export.
SNIPPET_KIND = "snippet"
#: The payload limits (features audit 8.5): a saved thing is a few shapes or a
#: board's worth, never a backup.
MAX_PAYLOAD_ITEMS = 500
MAX_PAYLOAD_BYTES = 512 * 1024
MAX_SKETCH_DATA_CHARS = 200_000
MAX_NAME = 120
MAX_TAGS = 20
#: Recent shows this many, newest first.
RECENT_LIMIT = 12
EXPORT_FORMAT = "memorymap-library"
OBJECT_TYPES = ("text", "image", "frame")
STYLE_KEYS = frozenset(
    {"color", "width", "dash", "fill", "fillOpacity", "noStroke", "startCap", "endCap", "font_size",
     "bold", "italic", "align", "bg", "border_color", "shape"}
)

logger = logging.getLogger(__name__)


# --- payloads -----------------------------------------------------------------


#: A `/media/<name>` reference, or a rendered page of an uploaded PDF
#: (`/media/pdf-page/<name>.pdf/<n>`), which points at the PDF's own upload.
_MEDIA_REF_RE = re.compile(r"/media/(?:pdf-page/([A-Za-z0-9][A-Za-z0-9._-]{0,115}\.pdf)/\d{1,3}|([A-Za-z0-9][A-Za-z0-9._-]{0,119}))")


def _media_upload(match: re.Match) -> str:
    return f"/media/{match.group(1) or match.group(2)}"


def _media_urls(value: Any) -> list[str]:
    """The upload behind every `/media/...` string anywhere in a payload."""
    return [_media_upload(m) for m in _MEDIA_REF_RE.finditer(json.dumps(value))]


def _clean_number(value: Any, default: float = 0.0) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    return number if math.isfinite(number) and abs(number) < 1e7 else default


def _clean_sketch_item(raw: dict, item: dict[str, Any]) -> None:
    """A drawing's path data, without the links and references a copy must not carry."""
    data = raw.get("data")
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except ValueError:
            raise _fail("A drawing's data is not JSON.") from None
    if not isinstance(data, dict) or not isinstance(data.get("d", ""), str):
        raise _fail("A drawing needs its path.")
    data.pop("sourceId", None)
    data.pop("targetId", None)
    data.pop("library_ref", None)
    if len(json.dumps(data)) > MAX_SKETCH_DATA_CHARS:
        raise _fail("One drawing in this item is too large.")
    item.update(kind="sketch", data=data)


def _clean_object_item(raw: dict, item: dict[str, Any]) -> None:
    """A text, picture or frame, its data through the board's own validator."""
    kind = raw.get("type")
    if kind not in OBJECT_TYPES:
        raise _fail(f"A library item holds text, pictures and frames, not {kind}.")
    data = dict(raw.get("data") or {})
    data.pop("library_ref", None)
    data.pop("comments", None)
    data.pop("diagram_id", None)  # a template does not point at a notebook row (1621 D3)
    try:
        checked = WhiteboardObjectData(**data).model_dump(exclude_none=True)
    except ValueError as err:
        logger.info("board library: an item did not validate: %s", err)
        raise _fail("An item's data is not valid.") from None
    url = checked.get("url") or ""
    if kind == "image" and not (MEDIA_URL_RE.match(url) or PDF_PAGE_URL_RE.match(url)):
        raise _fail("A picture in the library is one of this notebook's uploads.")
    item.update(
        kind="object", type=kind, data=checked,
        x=_clean_number(raw.get("x")), y=_clean_number(raw.get("y")),
        w=max(20.0, min(4000.0, _clean_number(raw.get("w"), 200))),
        h=max(20.0, min(4000.0, _clean_number(raw.get("h"), 120))),
    )
    rotation = raw.get("rotation")
    if rotation is not None:
        item["rotation"] = max(-360.0, min(360.0, _clean_number(rotation)))


#: How each kind of item is cleaned; a kind not here is refused.
_ITEM_CLEANERS = {"sketch": _clean_sketch_item, "object": _clean_object_item}


def _clean_items(items: list, keys: set) -> list[dict]:
    """The items of an element payload, each with a unique key; fills `keys`."""
    clean: list[dict] = []
    for raw in items:
        if not isinstance(raw, dict):
            raise _fail("Each item is an object.")
        key = str(raw.get("key") or f"k{len(clean)}")[:40]
        if key in keys:
            raise _fail("Two items share a key.")
        keys.add(key)
        group = raw.get("group")
        item: dict[str, Any] = {"key": key, "z": int(_clean_number(raw.get("z"), 0))}
        if isinstance(group, str) and group:
            item["group"] = group[:40]
        kind = raw.get("kind")
        cleaner = _ITEM_CLEANERS.get(kind) if isinstance(kind, str) else None
        if cleaner is None:
            raise _fail("An item is a drawing or an object.")
        cleaner(raw, item)
        clean.append(item)
    return clean


def _held_links(raw_links: Any, keys: set) -> list[dict]:
    """The links with both ends among `keys`; whatever else a file holds there is no link."""
    def held(link: Any) -> bool:
        return isinstance(link, dict) and all(isinstance(link.get(end), str) and link[end] in keys for end in ("from", "to"))

    return [link for link in raw_links if held(link)] if isinstance(raw_links, list) else []


def _clean_links(raw_links: Any, keys: set) -> list[dict]:
    """Links between items this payload holds, each a straight link at least."""
    links = []
    for raw in _held_links(raw_links, keys):
        data = raw.get("data") if isinstance(raw.get("data"), dict) else {}
        data = {k: v for k, v in data.items() if k not in ("sourceId", "targetId", "library_ref")}
        if not str(data.get("type", "")).startswith("link-"):
            data["type"] = "link-straight"
        links.append({"from": raw["from"], "to": raw["to"], "data": data})
    return links


def _clean_element(payload: dict) -> dict:
    """An element payload as stored: known kinds, bounded sizes, object data
    through the board's own validator, links only between items it holds."""
    items = payload.get("items")
    if not isinstance(items, list) or not items:
        raise _fail("A saved selection needs at least one item.")
    if len(items) > MAX_PAYLOAD_ITEMS:
        raise _fail(f"A library item holds at most {MAX_PAYLOAD_ITEMS} things.")
    keys: set = set()
    clean = _clean_items(items, keys)
    links = _clean_links(payload.get("links"), keys)
    box = payload.get("box") if isinstance(payload.get("box"), dict) else {}
    return {
        "box": {"w": max(1.0, _clean_number(box.get("w"), 100)), "h": max(1.0, _clean_number(box.get("h"), 100))},
        "items": clean,
        "links": links,
    }


def _clean_branch(payload: dict) -> dict:
    count = 0

    def walk(node: Any, depth: int) -> dict:
        nonlocal count
        count += 1
        if count > MAX_PAYLOAD_ITEMS or depth > 30:
            raise _fail(f"A saved branch holds at most {MAX_PAYLOAD_ITEMS} topics, 30 deep.")
        if not isinstance(node, dict):
            raise _fail("A branch is topics.")
        data = dict(node.get("data") or {})
        for key in ("library_ref", "comments", "ref_id", "order", "pinned", "collapsed"):
            data.pop(key, None)
        data["content"] = str(node.get("text") or data.get("content") or "")[:5000]
        try:
            checked = WhiteboardObjectData(**data).model_dump(exclude_none=True)
        except ValueError as err:
            logger.info("board library: a topic did not validate: %s", err)
            raise _fail("A topic's data is not valid.") from None
        text = checked.pop("content", "")
        return {"text": text, "data": checked, "children": [walk(c, depth + 1) for c in node.get("children") or []]}

    roots = payload.get("nodes")
    if not isinstance(roots, list) or not roots:
        raise _fail("A saved branch needs at least one topic.")
    return {"nodes": [walk(n, 0) for n in roots]}


def _clean_style(payload: dict) -> dict:
    style = payload.get("style") if isinstance(payload.get("style"), dict) else {}
    clean = {k: v for k, v in style.items() if k in STYLE_KEYS and isinstance(v, (str, int, float, bool))}
    if not clean:
        raise _fail("A saved style needs at least one property.")
    target = payload.get("target") if payload.get("target") in ("shape", "line", "text", "link") else "shape"
    return {"target": target, "style": clean}


def _clean_palette(payload: dict) -> dict:
    colours = [c.lower() for c in payload.get("colours") or [] if isinstance(c, str) and BOARD_BG_COLOR_RE.match(c)]
    if not colours:
        raise _fail("A palette needs at least one #rrggbb colour.")
    return {"colours": list(dict.fromkeys(colours))[:16]}


def _clean_template(payload: dict) -> dict:
    board = payload.get("board") if isinstance(payload.get("board"), dict) else {}
    out: dict[str, Any] = {"board": {
        "type": board.get("type") if board.get("type") in ("board", "map") else "board",
        "layout": str(board.get("layout") or "")[:30] or None,
    }}
    if isinstance(board.get("theme"), dict):
        out["board"]["theme"] = board["theme"]
    background = board.get("background")
    if isinstance(background, dict):
        try:
            out["board"]["background"] = BoardBackground(**background).model_dump(exclude_none=True)
        except ValueError as err:
            logger.info("board library: a background did not validate: %s", err)
            raise _fail("A template's background is not valid.") from None
    if payload.get("element"):
        out["element"] = _clean_element(payload["element"])
    if payload.get("branch"):
        out["branch"] = _clean_branch(payload["branch"])
    if "element" not in out and "branch" not in out:
        raise _fail("A template needs something on it.")
    return out


#: One cleaner per kind of library item; `template` is the one left over.
_PAYLOAD_CLEANERS = {
    "element": _clean_element, "shape": _clean_element, "preset": _clean_element,
    "branch": _clean_branch, "style": _clean_style, "palette": _clean_palette,
}


def _clean_payload(kind: str, payload: Any) -> dict:
    if kind not in ITEM_KINDS:
        raise _fail(f"A library item is one of: {', '.join(ITEM_KINDS)}.")
    if not isinstance(payload, dict):
        raise _fail("A library item's payload is an object.")
    if len(json.dumps(payload)) > MAX_PAYLOAD_BYTES:
        raise _fail(f"This is too large for the library ({MAX_PAYLOAD_BYTES // 1024} KB at most).")
    for url in _media_urls(payload):
        if not MEDIA_URL_RE.match(url):
            raise _fail("A picture in the library is one of this notebook's uploads.")
    return _PAYLOAD_CLEANERS.get(kind, _clean_template)(payload)


def _clean_tags(tags: Any) -> list[str]:
    if not isinstance(tags, list):
        return []
    out = []
    for tag in tags:
        text = str(tag).strip().lower()[:40]
        if text and text not in out:
            out.append(text)
    return out[:MAX_TAGS]


# --- the routes ----------------------------------------------------------------


class LibraryItemOut(BaseModel):
    id: int
    library_id: int
    kind: str
    name: str
    tags: list[str] = []
    payload: dict = {}
    favourite: bool = False
    use_count: int = 0
    last_used_at: datetime | None = None
    version: int = 1
    updated_at: datetime | None = None


def _item_out(row: BoardLibraryItem) -> LibraryItemOut:
    return LibraryItemOut(
        id=row.id, library_id=row.library_id, kind=row.kind, name=row.name, tags=row.tags or [],
        payload=row.payload or {}, favourite=bool(row.favourite), use_count=row.use_count or 0,
        last_used_at=row.last_used_at, version=row.version or 1, updated_at=row.updated_at,
    )


def _yours(db: Session) -> BoardLibrary:
    """The default library, made the first time anything asks for it."""
    row = repo_bl.yours(db)
    if row is None:
        row = repo_bl.create_library(db, "Yours", "yours", 0)
    return row


def _library_out(row: BoardLibrary) -> dict:
    return {"id": row.id, "name": row.name, "kind": row.kind, "sort": row.sort}


def _name_matcher(words: list[str]):  # noqa: ANN202
    """A test for "every searched word is in the name or a tag"; with no
    words it accepts everything."""

    def matches(name: str, tags: list[str]) -> bool:
        text = " ".join([name.lower(), *tags])
        return all(w in text for w in words)

    return matches


def _item_rows(db: Session, kind: str | None, library_id: int | None, favourites: bool, deleted: bool) -> list[BoardLibraryItem]:
    """The person's saved items, newest first, narrowed by the query string.
    Snippets stay out of the panel unless that kind is asked for by name."""
    return repo_bl.items(db, kind, library_id, favourites, deleted, SNIPPET_KIND)


def _marks_and_recent(db: Session, rows: list[BoardLibraryItem]) -> tuple[dict, list[str]]:
    """Favourite and use marks on built-ins, and the most recently used refs
    across the person's items and the built-ins together. `rows` is every
    matching item before the limit cut, so a recent item is never cut away."""
    marked = repo_bl.marks(db)
    marks = {
        m.key: {
            "favourite": bool(m.favourite),
            "use_count": m.use_count or 0,
            "last_used_at": m.last_used_at.isoformat() if m.last_used_at else None,
        }
        for m in marked
    }
    used = [(r.last_used_at, f"item:{r.id}") for r in rows if r.last_used_at]
    used += [(m.last_used_at, f"builtin:{m.key}") for m in marked if m.last_used_at]
    return marks, [ref for _, ref in sorted(used, reverse=True)[:RECENT_LIMIT]]


@router.get("/board-library")
def list_library(
    response: Response,
    kind: str | None = None,
    q: str | None = None,
    library_id: int | None = None,
    favourites: bool = False,
    recent: bool = False,
    deleted: bool = False,
    limit: int = Query(default=1000, ge=1, le=5000),
    db: Session = Depends(get_session),
) -> dict:
    """The library: the person's libraries and items, the built-in sets'
    names (their entries are static files), and favourite and recent across
    both. With `q` or `kind`, built-in entries that match are listed too
    (the AI's `list_library` reads this; the panel filters on the client)."""
    yours = _yours(db)
    db.commit()
    libraries = repo_bl.libraries(db)
    rows = _item_rows(db, kind, library_id, favourites, deleted)
    words = (q or "").lower().split()
    matches = _name_matcher(words)
    items = [_item_out(r) for r in rows if matches(r.name, r.tags or [])]
    #: A library grows with what the person saves: the newest `limit`, and
    #: the whole count in a header so a caller can tell it was cut.
    response.headers["X-Total-Count"] = str(len(items))
    items = items[:limit]
    marks, recent_refs = _marks_and_recent(db, rows)
    out: dict[str, Any] = {
        "yours_id": yours.id,
        "libraries": [_library_out(lib) for lib in libraries],
        "items": [i.model_dump(mode="json") for i in items],
        "marks": marks,
        "recent": recent_refs,
        "sets": _builtin_set_names(),
        "shape_sets": _shape_sets(),
    }
    if words or kind:
        out["builtins"] = _builtin_matches(matches, words, kind)
    return out


class LibraryItemCreate(BaseModel):
    kind: str
    name: str = Field(min_length=1, max_length=MAX_NAME)
    tags: list[str] = []
    payload: dict
    library_id: int | None = None


def _library_or_404(db: Session, library_id: int | None) -> BoardLibrary:
    if library_id is None:
        return _yours(db)
    row = repo_bl.find_library(db, library_id)
    if row is None:
        raise HTTPException(status_code=404, detail="That library could not be found.")
    return row


@router.post("/board-library", status_code=201)
@events.writes("library_item", "created")
def create_library_item(body: LibraryItemCreate, db: Session = Depends(get_session)) -> dict:
    library = _library_or_404(db, body.library_id)
    payload = _clean_payload(body.kind, body.payload)
    row = repo_bl.create_item(
        db, library.id, body.kind, body.name.strip()[:MAX_NAME], _clean_tags(body.tags), payload
    )
    events.record(db, "created", "library_item", row.id, row.name[:80], payload={"after": {"name": row.name, "kind": row.kind}})
    db.commit()
    db.refresh(row)
    return _item_out(row).model_dump(mode="json")


class LibraryItemUpdate(BaseModel):
    name: bounds.name_of(MAX_NAME) | None = None
    tags: list[str] | None = None
    payload: dict | None = None
    favourite: bool | None = None
    library_id: int | None = None


def _item_or_404(db: Session, item_id: int) -> BoardLibraryItem:
    row = repo_bl.find_item(db, item_id)
    if row is None:
        raise HTTPException(status_code=404, detail="That library item could not be found.")
    return row


def _set_item_fields(row, body) -> dict:
    """Set the name, tags and favourite `body` carries; what they were before."""
    before = {"name": row.name, "tags": row.tags, "favourite": row.favourite, "version": row.version}
    if body.name is not None:
        row.name = body.name.strip()[:MAX_NAME]
    if body.tags is not None:
        row.tags = _clean_tags(body.tags)
    if body.favourite is not None:
        row.favourite = body.favourite
    return before


@router.put("/board-library/{item_id}")
@events.writes("library_item", "edited")
def update_library_item(item_id: int, body: LibraryItemUpdate, db: Session = Depends(get_session)) -> dict:
    row = _item_or_404(db, item_id)
    before = _set_item_fields(row, body)
    if body.library_id is not None:
        row.library_id = _library_or_404(db, body.library_id).id
    if body.payload is not None:
        row.payload = _clean_payload(row.kind, body.payload)
        row.version = (row.version or 1) + 1
    row.updated_at = utcnow()
    events.record(db, "edited", "library_item", row.id, row.name[:80],
                  payload={"before": before, "after": {"name": row.name, "tags": row.tags, "favourite": row.favourite, "version": row.version}})
    db.commit()
    db.refresh(row)
    return _item_out(row).model_dump(mode="json")


@router.delete("/board-library/{item_id}")
@events.writes("library_item", "deleted")
def delete_library_item(item_id: int, db: Session = Depends(get_session)) -> dict:
    """Into the library's bin: `restore` brings it back (the toast's Undo)."""
    row = _item_or_404(db, item_id)
    row.deleted_at = utcnow()
    events.record(db, "deleted", "library_item", row.id, row.name[:80])
    db.commit()
    return {"id": row.id, "deleted": True}


#: Declared before `/{item_id}/restore`, which would take `libraries` for an id.
class LibraryRestoreBody(BaseModel):
    token: str = Field(min_length=1, max_length=64)


@router.post("/board-library/libraries/restore", status_code=201)
def restore_library(body: LibraryRestoreBody, db: Session = Depends(get_session)) -> dict:
    """Undo of `DELETE /board-library/libraries/{id}`: the library, and the items it held, back (INBOX 898)."""
    config = deps.get_config()
    saved, _ = undo_bin.take(config.data_dir, "board-library", body.token)
    library = repo_bl.restore_library(db, saved)
    db.commit()
    db.refresh(library)
    undo_bin.finish(config.data_dir, body.token)
    return _library_out(library)


@router.post("/board-library/{item_id}/restore")
@events.writes("library_item", "restored")
def restore_library_item(item_id: int, db: Session = Depends(get_session)) -> dict:
    row = _item_or_404(db, item_id)
    row.deleted_at = None
    events.record(db, "restored", "library_item", row.id, row.name[:80])
    db.commit()
    db.refresh(row)
    return _item_out(row).model_dump(mode="json")


@router.post("/board-library/{item_id}/duplicate", status_code=201)
@events.writes("library_item", "created")
def duplicate_library_item(item_id: int, db: Session = Depends(get_session)) -> dict:
    src = _item_or_404(db, item_id)
    row = repo_bl.create_item(
        db, src.library_id, src.kind, f"{src.name} (copy)"[:MAX_NAME], list(src.tags or []),
        json.loads(json.dumps(src.payload or {})),
    )
    events.record(db, "created", "library_item", row.id, row.name[:80], payload={"after": {"name": row.name, "kind": row.kind}})
    db.commit()
    db.refresh(row)
    return _item_out(row).model_dump(mode="json")


class MarkBody(BaseModel):
    key: str = Field(min_length=3, max_length=120)
    favourite: bool


@router.post("/board-library/marks")
def mark_builtin(body: MarkBody, db: Session = Depends(get_session)) -> dict:
    """A built-in entry starred or unstarred."""
    if _builtin(body.key) is None:
        raise HTTPException(status_code=404, detail="That built-in shape could not be found.")
    mark = repo_bl.set_mark_favourite(db, body.key, body.favourite)
    db.commit()
    return {"key": body.key, "favourite": mark.favourite}


class LibraryBody(BaseModel):
    name: str = Field(min_length=1, max_length=80)


@router.post("/board-library/libraries", status_code=201)
def create_library(body: LibraryBody, db: Session = Depends(get_session)) -> dict:
    _yours(db)
    row = repo_bl.create_library(db, body.name.strip(), "custom", repo_bl.next_sort(db))
    db.commit()
    db.refresh(row)
    return _library_out(row)


@router.put("/board-library/libraries/{library_id}")
def rename_library(library_id: int, body: LibraryBody, db: Session = Depends(get_session)) -> dict:
    row = _library_or_404(db, library_id)
    row.name = body.name.strip()
    db.commit()
    return _library_out(row)


@router.delete("/board-library/libraries/{library_id}")
def delete_library(library_id: int, with_items: bool = False, db: Session = Depends(get_session)) -> dict:
    """A library goes; what it held moves to Yours, so nothing saved is lost.

    `with_items` takes the items with it: Undo of an import (INBOX 898), whose
    library should not leave its contents behind in Yours. Either way the
    answer carries the token `POST /board-library/libraries/restore` takes.
    """
    row = _library_or_404(db, library_id)
    if row.kind == "yours":
        raise HTTPException(status_code=409, detail="Yours is where everything you save goes; it stays.")
    held = repo_bl.held_items(db, row.id)
    saved = {"library": undo_bin.row_dict(row), "with_items": with_items, "items": [undo_bin.row_dict(i) for i in held]}
    moved = repo_bl.remove_library(db, row, held, with_items, None if with_items else _yours(db))
    token = undo_bin.stash(deps.get_config().data_dir, "board-library", saved)
    db.commit()
    return {"deleted": library_id, "moved": moved, "undo_token": token}


@router.get("/board-library/export")
def export_library(library_id: int | None = None, db: Session = Depends(get_session)) -> Response:
    """`memorymap-library-1.json`: one library and its live items."""
    library = _library_or_404(db, library_id)
    db.commit()
    rows = repo_bl.live_items(db, library.id, SNIPPET_KIND)
    body = {
        "format": EXPORT_FORMAT,
        "version": 1,
        "library": {"name": library.name},
        "items": [{"kind": r.kind, "name": r.name, "tags": r.tags or [], "payload": r.payload or {}} for r in rows],
    }
    name = safe_filename(library.name, "memorymap-library.json", "Library")
    return Response(
        content=json.dumps(body, indent=1),
        media_type="application/json",
        headers=attachment_headers(name),
    )


class ImportBody(BaseModel):
    format: str
    version: int = 1
    library: dict = {}
    items: list[dict] = []


def _import_item(raw: dict, have: set[str]) -> tuple[dict | None, str | None, int]:
    """(the cleaned payload or None when the item is skipped, its kind, pictures dropped)."""
    kind = raw.get("kind")
    payload = raw.get("payload")
    if not isinstance(payload, dict) or not isinstance(kind, str) or kind not in ITEM_KINDS:
        return None, kind, 0
    missing = list(dict.fromkeys(u for u in _media_urls(payload) if u not in have))
    if missing:
        payload = _drop_media(payload, set(missing))
    try:
        return _clean_payload(kind, payload), kind, len(missing)
    except HTTPException:
        return None, kind, len(missing)


@router.post("/board-library/import", status_code=201)
@events.writes("library_item", "imported")
def import_library(body: ImportBody, db: Session = Depends(get_session)) -> dict:
    """A library file into a new library named from it. New ids throughout;
    a picture this notebook does not have is dropped and counted."""
    if body.format != EXPORT_FORMAT or body.version != 1:
        raise _fail("This is not a Tessellate library file.")
    if len(body.items) > 2000:
        raise _fail("A library file holds at most 2,000 items.")
    have = {f"/media/{name}" for name in repo_bl.media_filenames(db)}
    name = str(body.library.get("name") or "Imported")[:80].strip() or "Imported"
    _yours(db)
    library = repo_bl.create_library(db, name, "imported", repo_bl.next_sort(db))
    made, skipped, dropped_media = 0, 0, 0
    for raw in body.items:
        clean, kind, lost = _import_item(raw, have)
        dropped_media += lost
        if clean is None:
            skipped += 1
            continue
        repo_bl.create_item(
            db, library.id, kind, str(raw.get("name") or "Untitled")[:MAX_NAME], _clean_tags(raw.get("tags")), clean,
            flush=False,
        )
        made += 1
    events.record(db, "imported", "library_item", library.id, f"{made} into {name}"[:80],
                  payload={"after": {"library": name, "items": made, "skipped": skipped, "dropped_media": dropped_media}})
    db.commit()
    return {"library": _library_out(library), "items": made, "skipped": skipped, "dropped_media": dropped_media}


def _drop_media(payload: dict, missing: set[str]) -> dict:
    """The payload without the items whose picture is not in this notebook."""
    def keep(item: Any) -> bool:
        return not (isinstance(item, dict) and any(u in missing for u in _media_urls(item)))

    out = dict(payload)
    if isinstance(out.get("items"), list):
        out["items"] = [i for i in out["items"] if keep(i)]
        keys = {i["key"] for i in out["items"] if isinstance(i, dict) and isinstance(i.get("key"), str)}
        out["links"] = _held_links(out.get("links"), keys)
    return json.loads(_MEDIA_REF_RE.sub(lambda m: "" if _media_upload(m) in missing else m.group(0), json.dumps(out)))


# --- placing --------------------------------------------------------------------


@router.post("/whiteboard/boards/{board_id}/place", status_code=201)
def place_library_item(board_id: int, body: PlaceBody, db: Session = Depends(get_session)) -> dict:
    """Make a library item's rows on a board (`entry/board_place.place`)."""
    return board_place.place(db, board_id, body)


MAX_PASTE_ITEMS = 500


class PasteItem(BaseModel):
    """One copied thing. `key` is the client's name for it, so a copied link
    can name the two ends (`src`, `dst`) without knowing their new ids."""

    key: str = Field(min_length=1, max_length=40)
    object: WhiteboardObjectBase | None = None
    sketch: WhiteboardSketchIn | None = None
    src: str | None = Field(default=None, max_length=40)
    dst: str | None = Field(default=None, max_length=40)


class PasteBody(BaseModel):
    items: list[PasteItem] = Field(min_length=1, max_length=MAX_PASTE_ITEMS)


def _point_link_ends(parsed: dict, item: PasteItem, keys: dict[str, tuple[str, int]]) -> None:
    """Point a copied link's ends at the rows its pasted ends became."""
    for end, key in (("source", item.src), ("target", item.dst)):
        if key and key in keys:
            parsed[f"{end}Kind"], parsed[f"{end}Id"] = keys[key]


def _paste_object(db: Session, target: int | None, item: PasteItem, keys: dict[str, tuple[str, int]]) -> WhiteboardObject:
    b = item.object
    _require_object_data(b)
    row = WhiteboardObject(
        kind=b.kind, board_id=target, x=b.x, y=b.y, z=b.z, width=b.width, height=b.height,
        rotation=b.rotation, group_id=b.group_id,
        data=json.dumps(_on_current_layer(db, target, b.data.model_dump(mode="json", exclude_none=True)), separators=(",", ":")),
    )
    repo_bl.add_row(db, row)
    keys[item.key] = ("object", row.id)
    return row


def _paste_sketch(db: Session, target: int | None, item: PasteItem, keys: dict[str, tuple[str, int]]) -> WhiteboardSketch:
    b = item.sketch
    try:
        parsed = json.loads(b.data)
    except ValueError:
        parsed = None
    data = b.data
    if isinstance(parsed, dict):
        _point_link_ends(parsed, item, keys)
        data = json.dumps(_on_current_layer(db, target, parsed))
    row = WhiteboardSketch(board_id=target, data=data, x=b.x, y=b.y, z=b.z, group_id=b.group_id)
    repo_bl.add_row(db, row)
    keys[item.key] = ("sketch", row.id)
    return row


def _process_pasted_images(db: Session, made_objects: list) -> None:
    from tessellate.core import media_process

    for o in made_objects:
        if o.kind == "image":
            media_process.process_referenced_uploads(db, deps.get_config().data_dir / "media", o.data)


def _record_paste(db: Session, board_id: int, made_sketches: list, made_objects: list) -> None:
    """One event for the paste, then one per row made, so each undoes alone."""
    events.record(db, "placed", "board", board_id, "pasted items",
                  payload={"after": {"sketches": [s.id for s in made_sketches], "objects": [o.id for o in made_objects]}})
    for s in made_sketches:
        events.record(db, "created", "whiteboard_sketch", s.id, f"drawing on board {board_id} (paste)",
                      payload={"after": _sketch_state(s)})
    for o in made_objects:
        events.record(db, "created", "whiteboard_object", o.id, f"{o.kind} on board {board_id} (paste)",
                      payload={"after": _object_state(o)})


@router.post("/whiteboard/boards/{board_id}/paste", status_code=201)
def paste_board_items(board_id: int, body: PasteBody, db: Session = Depends(get_session)) -> dict:
    """**A paste is one request** (WHITEBOARD_PLAN 1355): the copied objects
    and sketches are made in one transaction, then each copied link is made
    with its two ends pointed at the new rows, so a fifty-item paste is one
    round trip rather than fifty and a link between copies stays a link.
    `keys` maps each item's client key to its new kind and id."""
    target = None if board_id == 0 else board_id
    _require_board(db, target)
    keys: dict[str, tuple[str, int]] = {}
    made_objects, made_sketches = [], []

    # Links last: their ends have to exist before they can point at them.
    # An object has no ends: a stray src or dst is ignored, never a silent drop.
    made_objects.extend(_paste_object(db, target, item, keys) for item in body.items if item.object)
    for linked in (False, True):
        made_sketches.extend(
            _paste_sketch(db, target, item, keys)
            for item in body.items
            if item.sketch and bool(item.src or item.dst) == linked
        )
    _record_paste(db, board_id, made_sketches, made_objects)
    db.commit()
    for row in made_sketches + made_objects:
        db.refresh(row)
    _process_pasted_images(db, made_objects)
    return {
        "keys": {k: {"kind": v[0], "id": v[1]} for k, v in keys.items()},
        "sketches": [{"id": s.id, "board_id": s.board_id, "data": s.data, "x": s.x, "y": s.y, "z": s.z, "group_id": s.group_id} for s in made_sketches],
        "objects": [_object_to_out(o).model_dump(mode="json") for o in made_objects],
    }


class NewBoardBody(BaseModel):
    item_id: int | None = None
    builtin: str | None = Field(default=None, max_length=120)
    name: str = Field(min_length=1, max_length=100)
    ink: str | None = Field(default=None, max_length=7)


def _place_template_content(db: Session, board_id: int, entry_data: dict, probe: PlaceBody, ref: str, name: str) -> None:
    """Put a new board's starting content on it: an element at the middle of its box, or a map's branches."""
    kind = entry_data.get("kind", "element")
    payload = entry_data.get("payload") or {}
    if kind in ("element", "shape", "preset"):
        box = payload.get("box") or {}
        probe.x, probe.y = float(box.get("w", 0)) / 2, float(box.get("h", 0)) / 2
        _place_element(db, board_id, payload, probe, ref)
    elif kind == "branch":
        #: The central topic is the map's own name, as a blank map's is.
        _place_branch(db, board_id, payload, probe, ref, name)
    elif payload.get("element"):
        box = payload["element"].get("box") or {}
        probe.x, probe.y = float(box.get("w", 0)) / 2, float(box.get("h", 0)) / 2
        _place_element(db, board_id, payload["element"], probe, ref)
    elif payload.get("branch"):
        _place_branch(db, board_id, payload["branch"], probe, ref, entry_data.get("name"))


@router.post("/board-library/new-board", status_code=201)
@events.writes("board", "created")
def new_board_from_template(body: NewBoardBody, db: Session = Depends(get_session)) -> dict:
    """A board started from a template: its kind, layout, theme and look, then
    its content placed at the origin. A built-in element (a Kanban, a SWOT)
    is a template for a plain board."""
    probe = PlaceBody(item_id=body.item_id, builtin=body.builtin, x=0, y=0, ink=body.ink)
    entry_data, ref = _resolve(db, probe)
    payload = entry_data.get("payload") or {}
    kind = entry_data.get("kind", "element")
    settings = payload.get("board", {}) if kind == "template" else {"type": "branch" if kind == "branch" else "board"}
    #: A built-in map template names the layout it is drawn for (INBOX 715:
    #: a fishbone to the left, pros and cons on both sides, a brainstorm
    #: round its centre), so the map it starts is the shape its preview was.
    if kind == "branch" and entry_data.get("layout") in BOARD_LAYOUTS:
        settings["layout"] = entry_data["layout"]
    board_type = "map" if settings.get("type") in ("map", "branch") else "board"
    name = body.name.strip()
    entry = Entry(content=f"# {name}", is_board=True)
    _store_board_settings(entry, board_type, settings.get("layout") or (DEFAULT_MAP_LAYOUT if board_type == "map" else None))
    if settings.get("theme"):
        _store_board_theme(entry, settings["theme"])
    if settings.get("background"):
        _store_board_background(entry, BoardBackground(**settings["background"]))
    repo_bl.add_row(db, entry)
    events.record(db, "created", "board", entry.id, name[:80], payload={"after": {"title": name, "type": board_type, "from": ref}})
    _place_template_content(db, entry.id, entry_data, probe, ref, name)
    db.commit()
    board_type, layout = _board_settings(entry)
    return {"id": entry.id, "title": name, "type": board_type, "layout": layout}
