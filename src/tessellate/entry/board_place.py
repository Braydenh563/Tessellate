"""Placing a library item's rows on a board. The route (`api/routes_board_library`) and the chat tool both call `place`."""

from __future__ import annotations

import json
import re
import uuid
from typing import Any

from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.core.events import object_state as _object_state, sketch_state as _sketch_state
from tessellate.core import events
from tessellate.repo import board_library as repo_bl
from tessellate.core.database import WhiteboardObject, WhiteboardSketch, utcnow
from tessellate.entry.board_state import BOARD_BG_COLOR_RE, _board_settings, _on_current_layer
from tessellate.core.board_model import MAP_REFERENCE_KINDS, MAP_TOPIC_KIND, WhiteboardObjectData, _object_to_out
from tessellate.entry.board_builtins import INK, _builtin


def _fail(detail: str) -> HTTPException:
    return HTTPException(status_code=422, detail=detail)


_PATH_TOKEN = re.compile(r"[MmLlCcQqTtSsHhVvAaZz]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
_ARGS = {"M": 2, "L": 2, "T": 2, "C": 6, "S": 4, "Q": 4, "H": 1, "V": 1, "A": 7, "Z": 0}


def _path_num(v: float) -> str:
    text = f"{v:.2f}".rstrip("0").rstrip(".")
    return text if text not in ("-0", "") else "0"


def _map_path_args(cmd: str, args: list[float], sx: float, sy: float, dx: float, dy: float) -> list[str]:
    """One command's numbers, scaled and (when absolute) moved; arc radii scale, flags stay."""
    num = _path_num
    rel = cmd.islower()
    up = cmd.upper()
    if up == "A":
        rx, ry, rot, large, sweep, x, y = args
        px, py = (x * sx, y * sy) if rel else (x * sx + dx, y * sy + dy)
        return [num(abs(rx * sx)), num(abs(ry * sy)), num(rot), str(int(large)), str(int(sweep)), num(px), num(py)]
    if up == "H":
        return [num(args[0] * sx if rel else args[0] * sx + dx)]
    if up == "V":
        return [num(args[0] * sy if rel else args[0] * sy + dy)]
    out: list[str] = []
    for k in range(0, len(args), 2):
        x, y = args[k], args[k + 1]
        out += [num(x * sx), num(y * sy)] if rel else [num(x * sx + dx), num(y * sy + dy)]
    return out


def transform_path(d: str, sx: float = 1.0, sy: float = 1.0, dx: float = 0.0, dy: float = 0.0) -> str:
    """A path scaled about the origin then moved: absolute points map, relative
    ones scale, arc radii scale. The board's grammar (whiteboard.js's
    `wbTransformPathD`) plus the rest of SVG's, so a saved path round-trips."""
    tokens = _PATH_TOKEN.findall(d or "")
    out: list[str] = []
    i = 0
    cmd = None

    while i < len(tokens):
        tok = tokens[i]
        if tok.isalpha():
            cmd = tok
            i += 1
            out.append(cmd)
            if cmd in "Zz":
                continue
        elif cmd is None:
            break
        n = _ARGS[cmd.upper()]
        args = []
        for _ in range(n):
            if i >= len(tokens) or tokens[i].isalpha():
                break
            args.append(float(tokens[i]))
            i += 1
        if len(args) < n:
            break
        out += _map_path_args(cmd, args, sx, sy, dx, dy)
        # A repeated pair after M is an implicit L.
        if cmd == "M":
            cmd = "L"
        elif cmd == "m":
            cmd = "l"
    return " ".join(out)


class PlaceBody(BaseModel):
    item_id: int | None = None
    builtin: str | None = Field(default=None, max_length=120)
    #: The centre of the placed box, in board units.
    x: float = 0.0
    y: float = 0.0
    #: A size to scale the item to (a shape dragged out larger); its own box
    #: when absent.
    w: float | None = Field(default=None, gt=0, le=8000)
    h: float | None = Field(default=None, gt=0, le=8000)
    #: The colour an `"ink"` placeholder becomes: the pen the person holds.
    ink: str | None = Field(default=None, max_length=7)
    #: A branch goes under this topic; absent, it is a new trunk.
    parent_id: int | None = None


def _resolve(db: Session, body: PlaceBody) -> tuple[dict, dict]:
    """(entry, library_ref) for what is being placed."""
    if body.item_id is not None:
        row = repo_bl.find_item(db, body.item_id)
        if row is None or row.deleted_at is not None:
            raise HTTPException(status_code=404, detail="That library item could not be found.")
        row.use_count = (row.use_count or 0) + 1
        row.last_used_at = utcnow()
        return ({"kind": row.kind, "name": row.name, "payload": row.payload or {}},
                {"id": row.id, "version": row.version or 1})
    if body.builtin:
        entry = _builtin(body.builtin)
        if entry is None:
            raise HTTPException(status_code=404, detail="That built-in shape could not be found.")
        repo_bl.use_mark(db, body.builtin, utcnow())
        return entry, {"builtin": body.builtin}
    raise _fail("Say what to place: an item id or a built-in key.")


def _ink(value: Any, ink: str) -> Any:
    return ink if value == INK else value


def _place_sketch_part(db: Session, board_id: int | None, item: dict, geo: tuple, ink: str, ref: dict,
                       group_id: str | None) -> WhiteboardSketch:
    sx, sy, left, top = geo
    data = dict(item["data"])
    if "d" in data:
        data["d"] = transform_path(data["d"], sx, sy, left, top)
    for key in ("color", "fill"):
        if key in data:
            data[key] = _ink(data[key], ink)
    if isinstance(data.get("width"), (int, float)) and data["width"] and sx != 1:
        data["width"] = max(1, round(data["width"] * min(sx, sy) ** 0.5, 1))
    data["library_ref"] = ref
    row = WhiteboardSketch(board_id=board_id, data=json.dumps(data), x=0, y=0, z=int(item.get("z", 5)),
                           group_id=group_id)
    return repo_bl.add_row(db, row)


def _place_object_part(db: Session, board_id: int | None, item: dict, geo: tuple, ink: str, ref: dict,
                       group_id: str | None) -> WhiteboardObject:
    sx, sy, left, top = geo
    data = dict(item["data"])
    for key in ("color", "bg", "border_color"):
        if key in data:
            data[key] = _ink(data[key], ink)
    row = WhiteboardObject(
        board_id=board_id, kind=item["type"],
        data=json.dumps({**WhiteboardObjectData(**data).model_dump(exclude_none=True), "library_ref": ref}),
        x=left + item["x"] * sx, y=top + item["y"] * sy, z=int(item.get("z", 1)),
        width=max(20.0, item["w"] * sx), height=max(20.0, item["h"] * sy),
        rotation=item.get("rotation"), group_id=group_id,
    )
    return repo_bl.add_row(db, row)


def _place_link_part(db: Session, board_id: int | None, link: dict, ends: tuple, geo: tuple, ink: str,
                     ref: dict) -> WhiteboardSketch:
    a, b = ends
    sx, sy, left, top = geo
    data = dict(link["data"])
    for key in ("color",):
        if key in data:
            data[key] = _ink(data[key], ink)
    if isinstance(data.get("bend"), dict):
        data["bend"] = {"x": float(data["bend"].get("x", 0)) * sx, "y": float(data["bend"].get("y", 0)) * sy}
    # An elbow's bends (Phase B) were saved from the box's corner.
    if isinstance(data.get("points"), list):
        data["points"] = [
            {"x": left + float(p.get("x", 0)) * sx, "y": top + float(p.get("y", 0)) * sy}
            for p in data["points"][:50]
            if isinstance(p, dict)
        ]
    data.update(sourceId=a[1], sourceKind=a[0], targetId=b[1], targetKind=b[0], library_ref=ref)
    row = WhiteboardSketch(board_id=board_id, data=json.dumps(data), x=0, y=0, z=1)
    return repo_bl.add_row(db, row)


def _grouped_parts(payload: dict) -> list[dict]:
    """A multi-part element is one thing on the board: with no group named by
    the stencil itself, its parts share one, so a move or a resize takes
    them all (INBOX 1307). Ungroup still splits it."""
    parts = payload.get("items") or []
    if len(parts) > 1 and not any(p.get("group") for p in parts):
        parts = [{**p, "group": "_whole"} for p in parts]
    return parts


def _place_parts(db: Session, board_id: int | None, parts: list[dict], geo: tuple, ink: str, ref: dict,
                 ids: dict) -> tuple[list, list]:
    """Place each sketch and object part, sharing one fresh group id per named
    group; fills `ids` (stencil key to kind and row id) for the links."""
    groups: dict[str, str] = {}

    def group_for(raw: str | None) -> str | None:
        if not raw:
            return None
        groups.setdefault(raw, uuid.uuid4().hex[:24])
        return groups[raw]

    made_sketches, made_objects = [], []
    for item in parts:
        if item["kind"] == "sketch":
            row = _place_sketch_part(db, board_id, item, geo, ink, ref, group_for(item.get("group")))
            made_sketches.append(row)
            ids[item["key"]] = ("sketch", row.id)
        else:
            row = _place_object_part(db, board_id, item, geo, ink, ref, group_for(item.get("group")))
            made_objects.append(row)
            ids[item["key"]] = ("object", row.id)
    return made_sketches, made_objects


def _place_element(db: Session, board_id: int | None, payload: dict, body: PlaceBody, ref: dict) -> dict:
    box = payload.get("box") or {"w": 100, "h": 100}
    bw, bh = max(1.0, float(box.get("w", 100))), max(1.0, float(box.get("h", 100)))
    sx = (body.w / bw) if body.w else 1.0
    sy = (body.h / bh) if body.h else 1.0
    geo = (sx, sy, body.x - bw * sx / 2, body.y - bh * sy / 2)
    ink = body.ink if body.ink and BOARD_BG_COLOR_RE.match(body.ink) else "#3355ff"
    ids: dict = {}
    made_sketches, made_objects = _place_parts(db, board_id, _grouped_parts(payload), geo, ink, ref, ids)
    for link in payload.get("links") or []:
        a, b = ids.get(link["from"]), ids.get(link["to"])
        if a and b:
            made_sketches.append(_place_link_part(db, board_id, link, (a, b), geo, ink, ref))
    return {"sketches": made_sketches, "objects": made_objects}


def _map_has_no_centre(db: Session, board_id: int | None) -> bool:
    """True for a map board with no topic that is a root. A board that is not
    a map has no centre to want, and a map with one already has its trunk."""
    if board_id is None:
        return False
    entry = repo_bl.find_entry(db, board_id)
    if entry is None or _board_settings(entry)[0] != "map":
        return False
    return not repo_bl.has_board_root(db, board_id, MAP_REFERENCE_KINDS | {MAP_TOPIC_KIND})


def _place_branch(db: Session, board_id: int | None, payload: dict, body: PlaceBody, ref: dict,
                  name: str | None = None) -> dict:
    parent = None
    if body.parent_id is not None:
        parent = repo_bl.find_object(db, body.parent_id)
        if parent is None or parent.board_id != board_id or parent.kind not in MAP_REFERENCE_KINDS | {MAP_TOPIC_KIND}:
            raise HTTPException(status_code=404, detail="That topic is not on this board.")
    made = []
    # A sideways tree: each leaf takes the next row, and a topic with children
    # sits on its first child's row. The row was `parent's row + i`, so the
    # second child of one topic and the first child of the next landed on the
    # same spot (the Decision template's "Option B" under "Cost"), which a map
    # with no layout to tidy it kept as one box on another (INBOX 664).
    rows = [0]

    def add(node: dict, parent_id: int | None, depth: int) -> int:
        data = {**node.get("data", {}), "content": node.get("text", ""), "library_ref": ref}
        row = WhiteboardObject(
            board_id=board_id, kind="topic", data=json.dumps(WhiteboardObjectData(**{k: v for k, v in data.items() if k != "library_ref"}).model_dump(exclude_none=True) | {"library_ref": ref}),
            x=body.x + depth * 220, y=body.y, z=1, width=180, height=48, parent_id=parent_id,
        )
        repo_bl.add_row(db, row)
        made.append(row)
        kids = [add(child, row.id, depth + 1) for child in node.get("children") or []]
        if kids:
            at = kids[0]
        else:
            at = rows[0]
            rows[0] += 1
        row.y = body.y + at * 70
        return at

    nodes = list(payload.get("nodes") or [])
    #: A branch placed on a map with no central topic (INBOX 670) used to make
    #: one trunk per top-level topic. One top-level topic is already the centre
    #: (it has no parent); several go under a new centre named after the
    #: template, so a map has the one trunk it is built around.
    if parent is None and len(nodes) > 1 and _map_has_no_centre(db, board_id):
        #: A built-in template says how its centre is drawn (`payload.root`,
        #: K15): the preview shows a root box or an oval, so the map built
        #: from it does too.
        nodes = [{"text": (name or "Map").strip()[:200] or "Map", "data": dict(payload.get("root") or {}), "children": nodes}]
    for node in nodes:
        add(node, parent.id if parent is not None else None, 1 if parent is not None else 0)
    return {"sketches": [], "objects": made}


def _band_tops(db: Session, board_id: int | None, made: dict) -> tuple[int, list[int]]:
    """The highest z already on the board among the drawings and cards (one
    band since decision 43: notes, boxes, pictures, tables and strokes), and
    the frames' z values, leaving out the rows just placed."""
    sketch_top, note_top, others = repo_bl.band_tops(
        db, board_id, {r.id for r in made["sketches"]}, {r.id for r in made["objects"]}
    )
    top = max([0, sketch_top or 0, note_top or 0, *[o.z or 0 for o in others if o.kind != "frame"]])
    return top, [o.z or 0 for o in others if o.kind == "frame"]


def _stack_on_top(db: Session, board_id: int | None, made: dict) -> None:
    """Put placed rows on top of what is already on the board, keeping the
    stencil's own order among them (wb5).

    A stencil carries small fixed z values (a drawing 5, a card 1, a link 1),
    so a placement landed under, or tied with, anything already drawn above
    them. The board's stacking (`wbStackOrder` in whiteboard.js) is two
    bands: frames, then drawings and cards together (decision 43); each
    placed row takes the next z of its band in the stencil's order (z, then
    drawings before cards, as a tie paints), frames under the frames already
    there, as one drawn by hand does (`wbStackNewZ`)."""
    top, frame_zs = _band_tops(db, board_id, made)
    rank = {"sketch": 0, "object": 2}
    by_stencil = lambda pair: (pair[1].z or 0, rank[pair[0]], pair[1].id)  # noqa: E731
    frames = sorted((("object", r) for r in made["objects"] if r.kind == "frame"), key=by_stencil)
    rest = sorted([*(("sketch", r) for r in made["sketches"]), *(("object", r) for r in made["objects"] if r.kind != "frame")], key=by_stencil)
    for rows, first in (
        (frames, (min(frame_zs) - len(frames)) if frame_zs else 0),
        (rest, top + 1),
    ):
        for i, (_, row) in enumerate(rows):
            row.z = first + i
    db.flush()


def _onto_current_layer(db: Session, board_id: int | None, made: dict) -> None:
    """Placed rows go on the board's current layer, as anything drawn by hand
    does (canvasdepth2, `_on_current_layer`)."""
    for row in made["sketches"] + made["objects"]:
        row.data = json.dumps(_on_current_layer(db, board_id, json.loads(row.data)))


def _place_item_rows(db: Session, target: int | None, entry_data: dict, body: PlaceBody, ref: str) -> dict:
    """The rows of one library item by its kind; a template places its element or branch."""
    kind = entry_data.get("kind", "element")
    payload = entry_data.get("payload") or {}
    if kind in ("element", "shape", "preset"):
        return _place_element(db, target, payload, body, ref)
    if kind == "branch":
        return _place_branch(db, target, payload, body, ref, entry_data.get("name"))
    if kind == "template":
        if payload.get("element"):
            return _place_element(db, target, payload["element"], body, ref)
        if payload.get("branch"):
            return _place_branch(db, target, payload["branch"], body, ref, entry_data.get("name"))
        return {"sketches": [], "objects": []}
    raise _fail("A style or a palette is applied to what is selected, not placed.")


def _name_lone_shape(made: dict, name: str | None) -> None:
    """A shape placed from the library keeps the name it had there (`shapeName`): the board called a cylinder "Drawing"
    in Layers and to a screen reader, since only its outline came across. Several pieces stay as they are."""
    if not name or made["objects"] or len(made["sketches"]) != 1:
        return
    sketch = made["sketches"][0]
    data = json.loads(sketch.data)
    if data.get("shape") == "custom":
        sketch.data = json.dumps({**data, "shapeName": name[:80]}, separators=(",", ":"))


def place(db: Session, board_id: int, body: PlaceBody) -> dict:
    """Make a library item's rows on a board, in one transaction: one board
    event naming the placement and its rows, and each row's own `created`
    event, so every placed item replays like one drawn by hand (the board's
    time machine reads them; WHITEBOARD_PLAN decision 33). It was one
    `@events.writes` scope, which folded the rows' events into the board's
    with their values dropped, so a placed item had no log of its own.
    `board_id` 0 is the default scratch board. A template is not placed; it
    starts a board (`/board-library/new-board`)."""
    target = None if board_id == 0 else board_id
    if target is not None:
        entry = repo_bl.find_entry(db, target)
        if entry is None or entry.is_deleted:
            raise HTTPException(status_code=404, detail="That board could not be found.")
        entry.is_board = True
    entry_data, ref = _resolve(db, body)
    made = _place_item_rows(db, target, entry_data, body, ref)
    _name_lone_shape(made, entry_data.get("name"))
    _stack_on_top(db, target, made)
    _onto_current_layer(db, target, made)
    events.record(
        db, "placed", "board", target, f"{entry_data.get('name', 'item')} placed"[:80],
        payload={"after": {"library_ref": ref, "sketches": [{"id": s.id, **_sketch_state(s)} for s in made["sketches"]],
                           "objects": [{"id": o.id, **_object_state(o)} for o in made["objects"]]}},
    )
    for s in made["sketches"]:
        events.record(db, "created", "whiteboard_sketch", s.id, f"drawing on board {target} (library)",
                      payload={"after": _sketch_state(s)})
    for o in made["objects"]:
        events.record(db, "created", "whiteboard_object", o.id, f"{o.kind} on board {target} (library)",
                      payload={"after": _object_state(o)})
    db.commit()
    for row in made["sketches"] + made["objects"]:
        db.refresh(row)
    return {
        "name": entry_data.get("name"),
        "sketches": [{"id": s.id, "board_id": s.board_id, "data": s.data, "x": s.x, "y": s.y, "z": s.z, "group_id": s.group_id} for s in made["sketches"]],
        "objects": [_object_to_out(o).model_dump(mode="json") for o in made["objects"]],
    }
