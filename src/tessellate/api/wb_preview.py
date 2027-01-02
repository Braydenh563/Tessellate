"""A board's card in the library: the preview drawn from its items, its cache and fingerprint, and the thumbnail routes.

`routes_whiteboard` re-exports every name here that anything reads; imports run one way,
down the layer list in its docstring, never back to it.
"""

from __future__ import annotations

import json
import math
import re
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field
from tessellate.core.branch_scheme import scheme_from
from tessellate.repo import whiteboard as whiteboard_repo
from tessellate.repo.content import BOARDS
from tessellate.core.database import Entry, WhiteboardNode, WhiteboardObject, WhiteboardSketch
from tessellate.core.read_scope import scope
from sqlalchemy.orm import Session
from tessellate.core import board_thumbs, deps, text_memo
from tessellate.core.deps import get_session
from starlette.concurrency import run_in_threadpool
from tessellate.core.board_model import DEFAULT_BOARD_LAYOUT, MAP_REFERENCE_KINDS, MAP_TOPIC_KIND, map_look_names
from tessellate.entry.board_state import _board_background, _board_entry, _board_layers, _board_numbered, _board_settings, _board_theme

router = APIRouter()


#: The most points a board's thumbnail carries. Past a few dozen dots the picture stops telling boards apart, and the
#: payload grows with every card anyone adds.
PREVIEW_POINTS = 40


def _preview_bin(points: list[tuple[float, float]], cells: int) -> list[int]:
    """The row nearest the centre of each occupied cell, for a grid of about `cells` cells
    shaped like the points' span. Ascending indices."""
    min_x = min(x for x, _ in points)
    min_y = min(y for _, y in points)
    span_x = max(x for x, _ in points) - min_x
    span_y = max(y for _, y in points) - min_y
    if span_x and span_y:
        cols = max(1, min(cells, round(math.sqrt(cells * span_x / span_y))))
    else:
        cols = cells if span_x else 1
    rows = max(1, cells // cols)
    nearest: dict[tuple[int, int], tuple[float, int]] = {}
    for i, (x, y) in enumerate(points):
        fx = (x - min_x) / span_x * cols if span_x else 0.0
        fy = (y - min_y) / span_y * rows if span_y else 0.0
        cell = (min(cols - 1, int(fx)), min(rows - 1, int(fy)))
        off = (fx - cell[0] - 0.5) ** 2 + (fy - cell[1] - 0.5) ** 2
        if cell not in nearest or off < nearest[cell][0]:
            nearest[cell] = (off, i)
    return sorted(i for _, i in nearest.values())


def _preview_sample(points: list[tuple[float, float]]) -> list[int]:
    """Which rows a thumbnail keeps, as ascending indices: one per cell of a coarse grid.

    **By place, not by count** (L-whiteboard-146). Every Nth row of a 300-item grid, 20
    columns by 15 rows, was 40 blocks on four diagonal strands (20 distinct x, 14 distinct y),
    which is the stride's picture and not the board's. A grid of at most `PREVIEW_POINTS`
    cells is laid over the board's span, shaped like it, and each occupied cell keeps the
    row nearest its centre (`_preview_bin`): a grid stays a grid and an outlier keeps its
    cell. A board that fills few cells (two far clusters) is binned finer while it still
    fits the cap, so the budget is spent on what is there. Under the cap every row is kept.
    """
    if len(points) <= PREVIEW_POINTS:
        return list(range(len(points)))
    distinct = len(set(points))
    best: list[int] = []
    cells = PREVIEW_POINTS
    while cells <= PREVIEW_POINTS * 4096:
        kept = _preview_bin(points, cells)
        if len(kept) > PREVIEW_POINTS:
            break
        best = kept
        #: Full, or every distinct place already has its row: a finer grid adds nothing.
        if len(kept) >= min(PREVIEW_POINTS, distinct):
            break
        cells = cells * 5 // 4
    return best


#: `WB_STICKY_PAPERS[0]` (whiteboard-textedit.js): the paper a sticky has when none was picked.
PREVIEW_STICKY_PAPER = "#fff4a3"

#: The least board a thumbnail shows, in board units: a few cards' room, so one sticky is a sticky on a board and
#: not a rectangle filling the picture.
PREVIEW_MIN_EXTENT = (640.0, 360.0)

#: How far a thumbnail's shape is allowed to depart from a square, as
#: width/height. A board 30 times wider than it is tall is a real board, and
#: letterboxed honestly into a Library card it is a two-pixel band of grey:
#: past this the ratio stops being information and starts being an empty card.
PREVIEW_ASPECT_RANGE = (0.5, 3.0)


def _preview_frame(boxes: list[tuple[float, float, float, float]]) -> tuple[float, float, float, float]:
    """The part of the board a thumbnail draws, `(left, top, width, height)`, from the items' own boxes.

    **Edge to edge, each item's size included** (2026-12-22). The frame was the span between the items' top-left
    corners, so whatever stood furthest right or lowest began on the picture's edge and was cut there: three equal
    cards in a row drew as two cards and a sliver, and a map's last column of topics as a stack of stubs. It is at
    least `PREVIEW_MIN_EXTENT`, and one past `PREVIEW_ASPECT_RANGE` gets room added on its short side, so nothing
    is stretched; what is added is split between the two sides.
    """
    left = min(x for x, _, _, _ in boxes)
    top = min(y for _, y, _, _ in boxes)
    width = max(x + w for x, _, w, _ in boxes) - left
    height = max(y + h for _, y, _, h in boxes) - top
    low, high = PREVIEW_ASPECT_RANGE
    wide = max(width, PREVIEW_MIN_EXTENT[0])
    tall = max(height, PREVIEW_MIN_EXTENT[1], wide / high)
    wide = max(wide, tall * low)
    return left - (wide - width) / 2, top - (tall - height) / 2, wide, tall


#: How much of a card's own text the thumbnail carries. Enough to tell two
#: boards apart at a glance and no more, the label is drawn at a few pixels
#: high, so a longer string is only bytes.
PREVIEW_LABEL_CHARS = 28

#: What a thing is drawn at on the canvas when it has no size of its own,
#: so a thumbnail draws the same picture the board does. These mirror
#: `WB_CARD_DEFAULT_SIZE`, `WB_MAP_NODE_W/H` and the sketch's own box in
#: frontend/js/whiteboard.js; a card's width and height are nullable columns and
#: a sketch has none at all, so without a figure here every one of them would
#: have to be drawn as a point.
PREVIEW_DEFAULT_SIZES = {
    "card": (250.0, 150.0),
    "sketch": (200.0, 150.0),
    MAP_TOPIC_KIND: (200.0, 56.0),
}
PREVIEW_FALLBACK_SIZE = (200.0, 120.0)

#: `WhiteboardObjectPlace.height`'s default. On a map topic it was never measured: a topic is as tall as its words,
#: and one is stored only once somebody resizes it or the canvas measures it.
PREVIEW_UNMEASURED_HEIGHT = 120.0


#: The branch colours a map's thumbnail draws, in the order a first-level
#: branch claims them.
#:
#: **This is `d3.schemeTableau10`, copied.** The canvas takes that scale from
#: d3 at runtime (`wbMapColors`, whiteboard.js), and the thumbnail has to
#: agree with the canvas or the same map is two different pictures depending
#: on where you look at it. The server has no d3, and shipping a *branch
#: index* instead would only move the same duplication into app.js, where the
#: preview is drawn and d3 is not guaranteed to have loaded. Copied here, once,
#: with `tests/test_board_preview.py` asserting a preview's colours come from
#: this list.
MAP_BRANCH_PALETTE = [
    "#4e79a7",
    "#f28e2c",
    "#e15759",
    "#76b7b2",
    "#59a14f",
    "#edc949",
    "#af7aa1",
    "#ff9da7",
    "#9c755f",
    "#bab0ab",
]

#: **Every palette a map can pick, and the only copy of any of them**
#: (MINDMAP_PLAN.md decision 8). The canvas used to take its colours from
#: d3 at runtime while this file kept a copy for the thumbnail, so a second
#: palette would have been two more lists to keep in step. Now `/tree` hands
#: the canvas the resolved list (`MapTreeOut.palette`) and the thumbnail reads
#: the same name, so the two drawings cannot disagree. `classic` is the one
#: every map had (Tableau 10); the other three are d3's own categorical
#: schemes, copied: Dark2, Set2 and Category10.
MAP_BRANCH_PALETTES: dict[str, list[str]] = {
    #: What a map draws until it is given a look (decision 49): eight hues at one
    #: lightness, each 4.5:1 on white and 3:1 on the dark board, so no branch
    #: shouts over another, every line reads, and white is the ink on all of them.
    "calm": ["#3f78bd", "#ad5f26", "#38814f", "#8a62b5", "#b84f6a", "#1f7f86", "#86711f", "#64768a"],
    "classic": MAP_BRANCH_PALETTE,
    "deep": ["#1b9e77", "#d95f02", "#7570b3", "#e7298a", "#66a61e", "#e6ab02", "#a6761d", "#666666"],
    "soft": ["#66c2a5", "#fc8d62", "#8da0cb", "#e78ac3", "#a6d854", "#ffd92f", "#e5c494", "#b3b3b3"],
    "vivid": [
        "#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd",
        "#8c564b", "#e377c2", "#7f7f7f", "#bcbd22", "#17becf",
    ],
    #: The four added 2026-10-05 (§12.2 item 7: eight curated palettes).
    #: Set1 without its yellow, Paired without its pale green, d3's
    #: Observable10, and the dark ends of ColorBrewer's BrBG, PRGn and PiYG:
    #: each colour at least 1.6:1 on white, so a 3px branch never vanishes
    #: (`test_every_palette_colour_is_a_line_on_the_light_paper`).
    "bold": ["#e41a1c", "#377eb8", "#4daf4a", "#984ea3", "#ff7f00", "#a65628", "#f781bf", "#999999"],
    "paired": [
        "#1f78b4", "#33a02c", "#e31a1c", "#ff7f00", "#6a3d9a",
        "#b15928", "#a6cee3", "#fb9a99", "#fdbf6f", "#cab2d6",
    ],
    "bright": [
        "#4269d0", "#efb118", "#ff725c", "#6cc5b0", "#3ca951",
        "#ff8ab7", "#a463f2", "#97bbf5", "#9c6b4e", "#9498a0",
    ],
    "earth": [
        "#8c510a", "#35978f", "#762a83", "#c51b7d", "#4d9221",
        "#bf812d", "#01665e", "#9970ab", "#b35806", "#542788",
    ],
}


def _branch_colours(palette: str) -> list[str]:
    """A named palette's colours, or the scheme made from a colour of the person's own."""
    if palette.startswith("#"):
        return scheme_from(palette)
    return MAP_BRANCH_PALETTES.get(palette, MAP_BRANCH_PALETTE)


def _board_palette(theme: dict) -> list[str]:
    """The branch colours a map with this theme draws."""
    return _branch_colours(map_look_names(theme)[1])


#: What a map's or a topic's own line can say, and the words a branch says it in (`WB_MAP_LINE_WORDS`).
LINE_FIELDS = ("edge_line", "edge_style", "edge_width", "edge_dashed")
LINE_STYLES = ("tapered", "even", "dotted", "dashed", "double", "hand")
LINE_SHAPES = ("curve", "elbow", "straight")
#: The layouts that draw something other than a curve (`WB_MAP_LAYOUT_EDGE`).
LAYOUT_SHAPES = {"logic-right": "elbow", "tree-table": "elbow", "fishbone": "straight"}


def _said_line(data: dict) -> dict:
    """What one topic, or the map's theme, says about its line: `{"line", "shape"}`, only what it says."""
    said = {"line": data.get("edge_line") or ("dashed" if data.get("edge_dashed") else None), "shape": data.get("edge_style")}
    return {key: word for key, word in said.items() if word}


def _line_looks(parents: dict[int, int | None], topics: dict, theme: dict, layout: str) -> dict[int, tuple[int, str, str]]:
    """Each topic's line as `(steps out, style, shape)`: 1 for a main branch, 2 for the next, 3 for the twigs. A line's own
    choice wins over its branch's, the nearest branch over one further in, and any of them over the map's."""
    looks: dict[int, tuple[int, str, str]] = {}
    children = _branch_children(parents)
    top = {"shape": LAYOUT_SHAPES.get(layout, "curve"), **_said_line(theme)}
    pending = [(root, 0, top) for root in children.get(None, [])]
    while pending:
        topic, step, above = pending.pop()
        if topic in looks:
            continue
        data = topics.get(topic) or {}
        words = str(data.get("branch_line") or "").split()
        said = {**above}
        for word in words:
            if word in LINE_STYLES or word in LINE_SHAPES:
                said["line" if word in LINE_STYLES else "shape"] = word
        own = {**said, **_said_line(data)}
        looks[topic] = (min(3, step), own.get("line") or ("tapered" if own["shape"] == "curve" else "even"), own["shape"])
        pending.extend((child, step + 1, said) for child in children.get(topic, []))
    return looks


def _preview_look(entry: Entry | None) -> tuple[str, list[str], bool, bool]:
    """`(name, colours, rainbow, calm)`: how this board's thumbnail is drawn.

    The name goes in both cache keys, so a look picked is a picture redrawn; an
    ordinary board keeps `classic`, the name it always had, since it has no
    branches to colour and its stored picture is still right.
    """
    theme = _board_theme(entry)
    hierarchy, palette = map_look_names(theme)
    if _board_settings(entry)[0] != "map":
        hierarchy = palette = "classic"
    calm = hierarchy == "calm"
    name = f"calm-{palette}" if calm else palette
    if _board_settings(entry)[0] == "map":
        #: The map's own line is in the picture too, and `taper` retires those drawn while every line was one width.
        name = "-".join([name, "taper", *(f"{field}:{theme[field]}" for field in LINE_FIELDS if theme.get(field))])
    return name, _branch_colours(palette), bool(theme.get("rainbow")), calm


#: A topic's box in the calm look, per level (the centre, a main branch, the
#: rest): text size, a character's mean width, the room round the words (across,
#: down) and the widest box. `.wb-map-node[data-look="calm"]` in
#: library-lazy.css draws these; a thumbnail has no text to measure.
CALM_BOXES = ((20, 10.6, 40, 34, 280), (16, 8.4, 24, 21, 240), (14, 7.1, 16, 14, 240))
CALM_SHAPES = ("solid", "tint", "plain")


def _map_levels(parents: dict[int, int | None]) -> dict[int, int]:
    """Each topic's level, 0 to 2 (`wbMapLevels` is the canvas's copy)."""
    children = _branch_children(parents)
    levels: dict[int, int] = {}
    pending = [
        (root, 0 if place == 0 or children.get(root) else 2)
        for place, root in enumerate(sorted(children.get(None, [])))
    ]
    while pending:
        node_id, level = pending.pop()
        if node_id not in levels:
            levels[node_id] = level
            pending.extend((child, min(2, level + 1)) for child in children.get(node_id, []))
    return levels


def _calm_box(level: int, words: str) -> tuple[float, float]:
    """How big the calm look draws a topic that says `words`."""
    size, char, across, down, widest = CALM_BOXES[level]
    lines = [max(1, math.ceil(len(line) * char / (widest - across))) for line in (words or " ").split("\n")]
    longest = max(len(line) for line in (words or " ").split("\n"))
    return min(widest, longest * char + across), sum(lines) * size * 1.35 + down


def _branch_children(parents: dict[int, int | None]) -> dict[int | None, list[int]]:
    """Each node's children by parent, a missing parent read as a root, and a
    root's children ordered by the oldest id in each branch.

    **A branch is as old as its oldest topic** (the owner, 2026-10-10: "when
    I added a mindmap node in between, it changed the colour of the other
    nodes in the branch"). A topic put between a root and its child is the
    newest id on the map, so ordering a root's children by their own id sent
    the moved branch to the end of the palette and shifted every branch after
    it. Ordered by the oldest id in each branch, it takes the place (and the
    colour) of the branch it now holds. A map nobody re-parented orders as
    before: a branch's own topic is its oldest. `canvas.wbMapColors` agrees.
    """
    children: dict[int | None, list[int]] = {}
    for node_id, parent_id in parents.items():
        key = parent_id if parent_id in parents else None
        children.setdefault(key, []).append(node_id)
    walk_order: list[int] = []
    visited: set[int] = set()
    pending = list(children.get(None, []))
    while pending:
        node_id = pending.pop()
        if node_id in visited:
            continue
        visited.add(node_id)
        walk_order.append(node_id)
        pending.extend(children.get(node_id, []))
    oldest: dict[int, int] = {}
    for node_id in reversed(walk_order):
        oldest[node_id] = min([node_id, *(oldest[c] for c in children.get(node_id, []) if c in oldest)])
    #: Every list, not only a root's: rainbow colours a topic by its place among its siblings at any depth.
    for siblings in children.values():
        siblings.sort(key=lambda c: oldest.get(c, c))
    return children


def _rainbow_pick(palette: list[str], slot: int, inherited: str | None) -> str:
    """The `slot`th colour of the palette that is not the parent's, so a child
    never wears its parent's colour (`wbMapRainbowPick` is the canvas copy)."""
    choices = [c for c in palette if c != inherited] or palette
    return choices[slot % len(choices)]


def _map_branch_colors(
    parents: dict[int, int | None],
    own: dict[int, str | None],
    palette: list[str] | None = None,
    rainbow: bool = False,
) -> dict[int, str]:
    """Every map node's branch colour, by object id: Coggle's rule, which the
    canvas already follows.

    A first-level topic (a *child of a root*, not a root) takes the next
    palette entry, and every descendant inherits it unless it sets its own
    `data.color`. Starting at the roots instead would paint a whole map one
    colour, which is the one thing branch colour exists not to do.

    Iterative rather than recursive: a map imported from a deep OPML file is
    still a tree, but nothing here should be able to turn a 1,000-deep import
    into a `RecursionError` in a *thumbnail*. `seen` also makes a cycle (a
    dangling or corrupt `parent_id`) terminate rather than hang, and any node
    whose parent is missing is treated as a root, which is what every other
    reader of `parent_id` does.
    """
    palette = palette or MAP_BRANCH_PALETTE
    children = _branch_children(parents)
    colors: dict[int, str] = {}
    seen: set[int] = set()
    branch = 0
    # (id, the colour inherited from above, depth from its root, place among siblings)
    stack: list[tuple[int, str | None, int, int]] = [
        (node_id, None, 0, 0) for node_id in reversed(children.get(None, []))
    ]
    while stack:
        node_id, inherited, depth, slot = stack.pop()
        if node_id in seen:
            continue
        seen.add(node_id)
        colour = own.get(node_id)
        if colour is None and depth == 1:
            # Depth 1 *is* the branch, and it is the only depth that ever
            # takes a new colour: the client decides this by asking whether
            # the colour handed down was null, which is true for exactly one
            # generation, a root's own children.
            colour = palette[branch % len(palette)]
            branch += 1
        if colour is None and rainbow and depth > 1:
            colour = _rainbow_pick(palette, slot, inherited)
        if colour is None:
            colour = inherited
        if colour:
            colors[node_id] = colour
        kids = children.get(node_id, [])
        stack.extend(
            (child_id, colour, depth + 1, slot_of) for slot_of, child_id in reversed(list(enumerate(kids)))
        )
    return colors


def _preview_size(
    kind: str, width: float | None, height: float | None
) -> tuple[float, float]:
    """How big this thing is on the board, falling back to what the canvas
    would draw it at.

    A card's `width`/`height` are nullable columns and a sketch has neither,
    so "no size stored" is the common case rather than the odd one, and it
    means "the default", not "zero". A map topic carrying the schema's own
    default is one of those too: drawn at it, siblings 56px tall and 90 apart
    lay over each other in the thumbnail.
    """
    if kind == MAP_TOPIC_KIND and height == PREVIEW_UNMEASURED_HEIGHT:
        height = None
    default = PREVIEW_DEFAULT_SIZES.get(kind, PREVIEW_FALLBACK_SIZE)
    w = float(width) if width else default[0]
    h = float(height) if height else default[1]
    return (max(1.0, w), max(1.0, h))


#: **A drawn stroke's own box, from its path data.** The server's copy of
#: `wbPathBBox` (whiteboard.js), and it is a copy on purpose: the thumbnail has
#: to be the same picture as the canvas, and the canvas measures a sketch by its
#: path because a sketch has no width or height columns to measure instead.
#:
#: Why the preview needs it at all, which is the whole of INBOX 164's "one
#: squiggle": a sketch is stored with `x = 0, y = 0` and its strokes written in
#: absolute board coordinates (see the save in whiteboard.js: `x: 0, y: 0`), so
#: a preview that reads `sketch.x`/`sketch.y` puts **every** sketch on a board
#: at the board's origin, at one default size. Measured on a board with eight of
#: them: eight marks at one position (8.8, 45.5) and one size (29.4x14.7), which
#: paints as a single squiggle in the corner however much was drawn.
#:
#: The same command set the canvas handles, and no more: `M`/`L` absolute
#: points, `C` through its control points (a bound, not the true curve extent,
#: which is what the canvas settles for too), relative `h`/`v`, and the `a`
#: half-arc pair the ellipse tool draws, whose own note in whiteboard.js
#: explains why reading the chord's midpoint is exact for that one shape. An
#: unparseable or empty path returns None and the caller falls back to the
#: stored position and the default size, which is what every sketch got before.
_PATH_TOKENS = re.compile(r"[MLCHVAZmlchvaz]|-?\d*\.?\d+(?:[eE]-?\d+)?")


def _path_bbox(d: str) -> tuple[float, float, float, float] | None:
    """`(min_x, min_y, width, height)` of an SVG path, or None."""
    tokens = _PATH_TOKENS.findall(d or "")
    if not tokens:
        return None
    i = 0
    px = py = 0.0
    min_x = min_y = float("inf")
    max_x = max_y = float("-inf")

    def visit(x: float, y: float) -> None:
        nonlocal min_x, min_y, max_x, max_y
        min_x, min_y = min(min_x, x), min(min_y, y)
        max_x, max_y = max(max_x, x), max(max_y, y)

    def number() -> float:
        nonlocal i
        try:
            value = float(tokens[i])
        except (IndexError, ValueError):
            raise _PathEnd from None
        i += 1
        return value

    try:
        while i < len(tokens):
            cmd = tokens[i]
            i += 1
            if cmd in ("M", "L"):
                px, py = number(), number()
                visit(px, py)
            elif cmd == "C":
                points = [number() for _ in range(6)]
                visit(points[0], points[1])
                visit(points[2], points[3])
                visit(points[4], points[5])
                px, py = points[4], points[5]
            elif cmd == "h":
                px += number()
                visit(px, py)
            elif cmd == "v":
                py += number()
                visit(px, py)
            elif cmd == "a":
                rx, ry = number(), number()
                for _ in range(3):  # rotation and the two flags: not a bound
                    number()
                ex, ey = number(), number()
                mid_x, mid_y = px + ex / 2, py + ey / 2
                visit(mid_x - rx, mid_y - ry)
                visit(mid_x + rx, mid_y + ry)
                px, py = px + ex, py + ey
            # Z/z closes back to the last M and moves nothing.
    except _PathEnd:
        # Path data ended mid-command; keep the bounds accumulated so far.
        # This function is intentionally tolerant of truncated stroke paths.
        pass
    if min_x == float("inf"):
        return None
    return (min_x, min_y, max_x - min_x, max_y - min_y)


class _PathEnd(Exception):
    """A path that ran out of numbers mid-command: take what was read."""


#: The floor on a drawn stroke's own extent, in board pixels. A single dot or a
#: perfectly straight horizontal line has a zero-height box, and a zero-height
#: box normalises to nothing and draws nothing at all: the one thing a preview
#: of a drawing must not do is leave the drawing out.
PREVIEW_SKETCH_MIN = 8.0


def _sketch_preview(
    sketch: WhiteboardSketch,
) -> tuple[float, float, float, float, str | None, str | None]:
    """`(x, y, w, h, shape, colour)` for one drawn stroke.

    The position is the stroke's own top-left corner in board coordinates, plus
    whatever `x`/`y` the row carries: a freshly drawn sketch has 0, 0 there and
    a moved one has the offset a drag applied, and the canvas adds the two the
    same way (`wbItemBBox` reads the path, the group carries the translate).

    `shape` is the tool it was drawn with, which is what lets the thumbnail draw
    a rectangle as a rectangle and a pen stroke as a scribble rather than
    drawing one generic wave for all of them; `colour` is its own ink, so a
    board drawn in three colours previews in three colours.
    """
    data: dict = {}
    try:
        parsed = json.loads(sketch.data or "{}")
        data = parsed if isinstance(parsed, dict) else {}
    except (TypeError, ValueError):
        data = {}
    shape = data.get("shape")
    shape = shape if isinstance(shape, str) and shape else None
    colour = data.get("color")
    colour = colour if isinstance(colour, str) and colour else None
    box = _path_bbox(str(data.get("d") or ""))
    ox, oy = float(sketch.x), float(sketch.y)
    if box is None:
        w, h = _preview_size("sketch", None, None)
        return (ox, oy, w, h, shape, colour)
    return (
        ox + box[0],
        oy + box[1],
        max(PREVIEW_SKETCH_MIN, box[2]),
        max(PREVIEW_SKETCH_MIN, box[3]),
        shape,
        colour,
    )


def _preview_items(
    rows: list[tuple[float, float, str, str, str | None, float, float, str | None]],
) -> list[dict]:
    """Each item in 0..1 of the frame the thumbnail draws (`_preview_frame`):
    where it is, what it *is*, what it says, what colour it is and **how big
    it is**.

    `color` is omitted rather than sent as null for the items that have none:
    a twenty-board list ships eight hundred of these.

    **`w` and `h` are why a board stopped previewing as identical grey
    blobs** (INBOX 68, the owner twice: "Boards & maps preview looks so bad,
    especially in the dashboard"). Positions alone cannot say that the banner
    across the top of a board is six times the width of the sticky under it,
    so every item was drawn as the same rectangle and the picture was of the
    renderer rather than of the board. They are fractions of the same frame
    as `x` and `y`.
    """
    if not rows:
        return []
    sampled = [rows[i] for i in _preview_sample([(row[0], row[1]) for row in rows])]
    left, top, wide, tall = _preview_frame([(x, y, w, h) for x, y, _, _, _, w, h, _ in sampled])
    items = []
    for x, y, kind, label, colour, w, h, shape in sampled:
        item = {
            "x": round((x - left) / wide, 4),
            "y": round((y - top) / tall, 4),
            "w": round(w / wide, 4),
            "h": round(h / tall, 4),
            "kind": kind,
            "label": label,
        }
        if colour:
            item["color"] = colour
        #: Only where there is one, for the reason `color` is omitted: a
        #: twenty-board list would otherwise ship eight hundred nulls.
        if shape:
            item["shape"] = shape
        items.append(item)
    return items


def _card_label(entry: Entry | None) -> str:
    """What is written on a card in a thumbnail: its note's title."""
    from tessellate.entry import manager_text

    if entry is None or entry.is_private:
        return ""
    # A card *is* a note, so its own title (or first words) is what is written
    # on it. A private note contributes its position and nothing else: the
    # same rule the Connections block and the Library's file-usage chips follow.
    text = manager_text.readable_content(entry)
    return manager_text.named(text)[:PREVIEW_LABEL_CHARS]


def _card_preview_rows(db: Session, board_id: int | None) -> list[tuple]:
    """One preview row per card on the board."""
    rows: list[tuple] = []
    for node in whiteboard_repo.rows_on(db, WhiteboardNode, board_id):
        label = _card_label(whiteboard_repo.entry(db, node.entry_id))
        rows.append(
            (
                float(node.x),
                float(node.y),
                "card",
                label,
                None,
                *_preview_size("card", node.width, node.height),
                None,
            )
        )
    return rows


def _link_preview(data: dict, boxes: dict) -> tuple | None:
    """A connector's preview row, from the centres of what it joins.

    A link has no path of its own (the canvas computes it from its two ends
    every render), so it fell through to the default box at the origin and
    drew as a pen scribble (dog2 item 14: "a straight link draws as a wavy
    squiggle"). Each end is the joined item's centre, or the free point it
    stops at; an end that cannot be found leaves the link out rather than
    drawing it somewhere it is not. `line-rise` is a line that climbs left to
    right, since a box alone cannot say which diagonal it runs along, and
    `line-flat` a level one (within 1 in 12), which the thumbnail's minimum
    block height would otherwise tilt. An upright one is narrow as it is.
    """
    ends = []
    for side in ("source", "target"):
        point = data.get(f"{side}Point")
        if isinstance(point, dict) and "x" in point and "y" in point:
            try:
                ends.append((float(point["x"]), float(point["y"])))
                continue
            except (TypeError, ValueError):
                return None
        box = boxes.get((data.get(f"{side}Kind") or "node", data.get(f"{side}Id")))
        if box is None:
            return None
        ends.append((box[0] + box[2] / 2, box[1] + box[3] / 2))
    (x1, y1), (x2, y2) = ends
    if ends[0] == ends[1]:
        return None
    colour = data.get("color")
    colour = colour if isinstance(colour, str) and colour else None
    dx, dy = abs(x2 - x1), abs(y2 - y1)
    if dy < PREVIEW_SKETCH_MIN or dy * 12 < dx:
        shape = "line-flat"
    else:
        shape = "line-rise" if (x2 - x1) * (y2 - y1) < 0 else "line"
    return (
        min(x1, x2),
        min(y1, y2),
        max(PREVIEW_SKETCH_MIN, abs(x2 - x1)),
        max(PREVIEW_SKETCH_MIN, abs(y2 - y1)),
        shape,
        colour,
    )


def _sketch_preview_rows(db: Session, board_id: int | None) -> list[tuple]:
    """One preview row per drawn stroke on the board."""
    rows: list[tuple] = []
    links: list[dict] = []
    #: What a connector's ends can be joined to, by (kind, id): a card is
    #: "node", as the canvas stores it.
    boxes: dict = {}
    for node in whiteboard_repo.rows_on(db, WhiteboardNode, board_id):
        boxes[("node", node.id)] = (float(node.x), float(node.y), *_preview_size("card", node.width, node.height))
    topics: dict[int, dict] = {}
    parents: dict[int, int | None] = {}
    for obj in whiteboard_repo.rows_on(db, WhiteboardObject, board_id):
        boxes[("object", obj.id)] = (
            float(obj.x),
            float(obj.y),
            *_preview_size(obj.kind or "object", obj.width, obj.height),
        )
        if obj.kind == MAP_TOPIC_KIND or obj.kind in MAP_REFERENCE_KINDS:
            topics[obj.id], parents[obj.id] = _object_data(obj), obj.parent_id
    #: A link into a folded branch ends at the topic that holds it.
    for topic, holder in _folded_away(topics, parents).items():
        boxes[("object", topic)] = boxes[("object", holder)]
    for sketch in whiteboard_repo.rows_on(db, WhiteboardSketch, board_id):
        try:
            parsed = json.loads(sketch.data or "{}")
        except (TypeError, ValueError):
            parsed = {}
        if isinstance(parsed, dict) and str(parsed.get("type") or "").startswith("link-"):
            links.append(parsed)
            continue
        #: **From the strokes, not from the row.** A sketch's `x`/`y` are 0 for
        #: every stroke the drawing tools make, with the path in absolute board
        #: coordinates, so reading them put every sketch on a board at the
        #: origin at one default size: eight of them measured as eight marks at
        #: one position and one size, which is INBOX 164's single squiggle.
        sx, sy, sw, sh, shape, colour = _sketch_preview(sketch)
        boxes[("sketch", sketch.id)] = (sx, sy, sw, sh)
        rows.append((sx, sy, "sketch", "", colour, sw, sh, shape))
    for data in links:
        row = _link_preview(data, boxes)
        if row is not None:
            sx, sy, sw, sh, shape, colour = row
            rows.append((sx, sy, "sketch", "", colour, sw, sh, shape))
    return rows


def _object_data(obj) -> dict:  # noqa: ANN001
    """An object's `data` as a dict, whatever was stored."""
    try:
        parsed = json.loads(obj.data)
    except (TypeError, ValueError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _object_words_and_paper(kind: str | None, data: dict) -> tuple[str, str | None]:
    """What a placed object says in a thumbnail, and the colour it stands on (None: the kind's own)."""
    label = ""
    if kind == MAP_TOPIC_KIND or kind == "text":
        # A topic *is* its text, as a text box or a sticky is: unlabelled boxes tell two maps apart no better than
        # a scatter of dots did (INBOX 68). An image has no label: what it says is a picture.
        label = str(data.get("content") or "")[:PREVIEW_LABEL_CHARS]
    #: The paper it has on the board: a sticky's yellow unless it was given another, any box's own fill.
    paper = data.get("bg") if kind == "text" else None
    paper = paper if isinstance(paper, str) and paper else (PREVIEW_STICKY_PAPER if data.get("sticky") else None)
    return label, paper


def _object_preview_rows(
    db: Session, board_id: int | None
) -> tuple[list[tuple], list[int | None], dict, dict, dict, dict]:
    """The board's objects as preview rows, with the tree the branch colours need:
    `(rows, owners, parent_of, tree_parents, own_colors, topics)`.

    `parent_of` carries only real parents and is what the edges are drawn
    from; `tree_parents` holds every map object's parent (roots at None) and
    `own_colors` its own `data.color`, which the branch-colour walk needs;
    `topics` is each map object's own data, for the look its level gives it.
    """
    rows: list[tuple] = []
    owners: list[int | None] = []
    parent_of: dict[int, int] = {}
    tree_parents: dict[int, int | None] = {}
    own_colors: dict[int, str | None] = {}
    topics: dict[int, dict] = {}
    # Ordered by id so the branch colours fall in the same order the canvas
    # gives them: the client walks the objects in the order `GET /whiteboard`
    # returns them, which is this one.
    objects = whiteboard_repo.objects_by_id(db, board_id)
    for obj in objects:
        data = _object_data(obj)
        label, paper = _object_words_and_paper(obj.kind, data)
        rows.append(
            (
                float(obj.x),
                float(obj.y),
                obj.kind or "object",
                label,
                paper,
                *_preview_size(obj.kind or "object", obj.width, obj.height),
                None,
            )
        )
        owners.append(obj.id)
        if obj.parent_id is not None:
            parent_of[obj.id] = obj.parent_id
        if obj.kind == MAP_TOPIC_KIND or obj.kind in MAP_REFERENCE_KINDS:
            tree_parents[obj.id] = obj.parent_id
            topics[obj.id] = data
            colour = data.get("color")
            own_colors[obj.id] = colour if isinstance(colour, str) and colour else None
    return rows, owners, parent_of, tree_parents, own_colors, topics


def _data_hash(data: dict, theme: dict) -> str:
    """What a topic's drawn size was measured against: its words, marks, date and the map's theme, not where it
    stands."""
    return board_thumbs.fingerprint_hash((json.dumps([data, theme], sort_keys=True),))


def _calm_rows(rows: list[tuple], owners: list, tree_parents: dict, topics: dict, drawn: dict, theme: dict) -> list[tuple]:
    """Map rows as the calm look draws them: as wide as the page drew them
    (`drawn`), else as their words, and a shape
    word the client draws by (`CALM_SHAPES`). A topic sized by hand keeps its
    box, and one given a shape, a fill or a picture of its own is drawn as a
    block, as it is on the canvas."""
    levels = _map_levels(tree_parents)
    out = []
    for row, owner in zip(rows, owners, strict=True):
        data = topics.get(owner)
        if data is not None:
            x, y, kind, label, colour, w, h, shape = row
            level = levels.get(owner, 2)
            seen = drawn.get(owner)
            if seen and seen[2] == _data_hash(data, theme):
                w, h = seen[0], seen[1]
            elif not data.get("sized"):
                w, h = (175, 135) if data.get("image") else _calm_box(level, str(data.get("content") or label))
            if not (data.get("shape") or data.get("fill") or data.get("core")):
                shape = CALM_SHAPES[level]
            row = (x, y, kind, label, colour, w, h, shape)
        out.append(row)
    return out


def _calm_board(
    db: Session, board_id: int | None, rows: list[tuple], owners: list, tree_parents: dict, topics: dict
) -> tuple[list[tuple], set]:
    """`_calm_rows` from what is stored for this board, and the topics whose lines are fishbone ribs: a fishbone's
    centres, and any branch given a fishbone of its own."""
    entry = whiteboard_repo.entry(db, board_id) if board_id else None
    drawn = board_thumbs.load_sizes(deps.get_config().data_dir, board_id or DEFAULT_BOARD_THUMB_ID)
    rows = _calm_rows(rows, owners, tree_parents, topics, drawn, _board_theme(entry))
    fish = _board_settings(entry)[1] == "fishbone"
    ribbed = {t for t, up in tree_parents.items() if (fish and up is None) or topics[t].get("branch_layout") == "fishbone"}
    return rows, ribbed


def _preview_aspect(rows: list[tuple], kept: list[int]) -> float:
    """The drawn frame's width over its height, which is the box the items were
    normalised into and therefore the box the client draws; 1 for an empty
    board."""
    if not kept:
        return 1.0
    _, _, wide, tall = _preview_frame([(rows[i][0], rows[i][1], rows[i][5], rows[i][6]) for i in kept])
    return round(wide / tall, 3)


#: One step of a timeline's, fishbone's or tree table's list, `WB_MAP_INDENT` on the canvas.
LIST_INDENT = 24


def _folded_away(data_of: dict[int, dict], parents: dict[int, int | None]) -> dict[int, int]:
    """Each topic inside a folded branch, and the outermost folded topic that stands for it on the canvas."""
    held: dict[int, int] = {}
    for topic in data_of:
        seen = {topic}
        above = parents.get(topic)
        while above is not None and above not in seen:
            seen.add(above)
            if data_of.get(above, {}).get("collapsed"):
                held[topic] = above
            above = parents.get(above)
    return held


def _list_rail(parent: tuple, child: tuple) -> tuple[float, float, float, float] | None:
    """A list row's line, in board units: down beside the words and in to the row, as `wbMapEdgeAnchors` draws it.
    None when the child does not stand one step in. The right-hand side is a sum of estimated widths, so it is
    allowed half a step."""
    px, py, pw, ph = parent[0], parent[1], parent[5], parent[6]
    cx, cy, cw, ch = child[0], child[1], child[5], child[6]
    half = LIST_INDENT / 2
    start = py + ph if cy + ch / 2 > py + ph / 2 else py
    if abs(cx - px - LIST_INDENT) < 1.5:
        return px + half, start, cx, cy + ch / 2
    if abs(cx + cw - (px + pw - LIST_INDENT)) < half:
        return px + pw - half, start, cx + cw, cy + ch / 2
    return None


def _edge_ends(parent: dict, child: dict) -> tuple[float, float, float, float]:
    """Where a branch line starts and stops in a thumbnail.

    Centre to centre under the classic look, whose filled boxes cover the ends.
    The calm look's tints and bare words cover nothing, so its lines run
    between the two facing sides, as the canvas draws them (decision 49).
    """
    px, py = parent["x"] + parent["w"] / 2, parent["y"] + parent["h"] / 2
    cx, cy = child["x"] + child["w"] / 2, child["y"] + child["h"] / 2
    if parent.get("shape") in CALM_SHAPES or child.get("shape") in CALM_SHAPES:
        if child["x"] >= parent["x"] + parent["w"]:
            px, cx = parent["x"] + parent["w"], child["x"]
        elif child["x"] + child["w"] <= parent["x"]:
            px, cx = parent["x"], child["x"] + child["w"]
        elif child["y"] >= parent["y"] + parent["h"]:
            py, cy = parent["y"] + parent["h"], child["y"]
        elif child["y"] + child["h"] <= parent["y"]:
            py, cy = parent["y"], child["y"] + child["h"]
    return round(px, 4), round(py, 4), round(cx, 4), round(cy, 4)


def _rib(parent: tuple, child: tuple) -> list[tuple[float, float]]:
    """A fishbone's line from its head, in board units: along the spine, then up or down to the topic's near
    corner, as `wbMapEdgePathD` draws it. One straight line ran through the rows in between."""
    px, py, pw, ph = parent[0], parent[1], parent[5], parent[6]
    cx, cy, cw, ch = child[0], child[1], child[5], child[6]
    spine = py + ph / 2
    right = cx + cw / 2 > px + pw
    away = 1 if right else -1
    start, end = px + pw if right else px, cx if right else cx + cw
    tip = cy + ch if cy + ch / 2 < spine else cy
    foot = end - away * min(abs(tip - spine) / 2, LIST_INDENT / 2)
    foot = max(start, foot) if right else min(start, foot)
    if foot == start and abs(end - start) > LIST_INDENT:
        lane = start + away * LIST_INDENT / 2
        kink = tip + (-LIST_INDENT if tip > spine else LIST_INDENT)
        return [(start, spine), (lane, spine), (lane, kink), (end, tip)]
    return [(start, spine), (foot, spine), (end, tip)]


def _edge_segments(parent: dict, child: dict, raw: tuple, raw_child: tuple, rib: bool) -> list[tuple]:
    """One parent's line to one child as `(x1, y1, x2, y2)` segments. The calm look's rib and list row are worked
    out on the board and scaled into the thumbnail by the parent's own box."""
    points = None
    if child.get("shape") in CALM_SHAPES:
        if rib:
            points = _rib(raw, raw_child)
        elif rail := _list_rail(raw, raw_child):
            points = [rail[:2], rail[2:]]
    if not points:
        return [_edge_ends(parent, child)]
    wide, tall = parent["w"] / raw[5], parent["h"] / raw[6]
    placed = [(parent["x"] + (x - raw[0]) * wide, parent["y"] + (y - raw[1]) * tall) for x, y in points]
    return [(*start, *end) for start, end in zip(placed, placed[1:], strict=False)]


def _preview_edges(
    parent_of: dict, owners: list, kept: list[int], items: list[dict], rows: list[tuple], ribbed: set, lines: dict
) -> list[dict]:
    """The lines from each kept child to its kept parent: one, or a fishbone rib's segments (`ribbed` names the
    parents that draw ribs). An edge takes the *child's* colour, which is what the canvas does: a branch is one
    colour from where it leaves the trunk all the way out. `step`, `line` and `shape` (when not a curve) are how thick and in which style
    (`_line_looks`), so the picture thins from trunk to twig as the map does."""
    edges: list[dict] = []
    if not parent_of:
        return edges
    at = {owners[i]: n for n, i in enumerate(kept) if owners[i] is not None}
    for child_id, parent_id in parent_of.items():
        if child_id in at and parent_id in at:
            child, parent = items[at[child_id]], items[at[parent_id]]
            segments = _edge_segments(
                parent, child, rows[kept[at[parent_id]]], rows[kept[at[child_id]]], parent_id in ribbed
            )
            for ends in segments:
                edge = dict(zip(("x1", "y1", "x2", "y2"), (round(v, 4) for v in ends), strict=True))
                if child.get("color"):
                    edge["color"] = child["color"]
                if child_id in lines:
                    edge["step"], edge["line"], shape = lines[child_id]
                    if shape != "curve":
                        edge["shape"] = shape
                edges.append(edge)
    return edges


def _board_preview(
    db: Session, board_id: int | None, palette: list[str] | None = None, rainbow: bool = False, calm: bool = False
) -> tuple[list[dict], list[dict], float]:
    """Everything placed on one board, as a thumbnail: `(items, edges, aspect)`.

    Cards, sketches *and* objects. Cards alone was the first version and it
    is why a sketch-only board previewed as an empty rectangle: the count
    line said "2 sketches" beside a picture of nothing.

    **Edges are computed from the sampled items, not from the board.** The
    sampler drops items on a large board (`PREVIEW_POINTS`), and an edge
    whose other end was dropped would be a line to nowhere, so an edge is
    emitted only when both of its ends survived sampling, and it reuses the
    normalised coordinates the items already got rather than normalising a
    second time against different bounds.

    **`aspect` is the shape the normalisation threw away.** Positions come
    back in 0..1 on both axes, so the client cannot tell a tall map from a
    wide board and drew both stretched into the card's box. It is the shape of
    the same frame the items were normalised into (`_preview_frame`).
    """
    #: The eighth slot is a drawn stroke's own tool (`line`, `rect`,
    #: `ellipse`, `pen`, ...), `None` for everything that is not a sketch: a
    #: thumbnail that draws one generic wave for every shape on the board is
    #: the half of INBOX 164 the positions do not explain.
    rows = _card_preview_rows(db, board_id) + _sketch_preview_rows(db, board_id)
    #: Which object each row came from, positionally, `None` for a card or a
    #: sketch, which have no tree. Only map nodes ever claim a parent, so an
    #: ordinary board leaves `parent_of` empty and pays for nothing.
    owners: list[int | None] = [None] * len(rows)
    object_rows, object_owners, parent_of, tree_parents, own_colors, topics = _object_preview_rows(db, board_id)
    rows += object_rows
    owners += object_owners

    # **The branch colours, computed here and not in the client.** Every node
    # drew in one grey before this, so a map's thumbnail showed its structure
    # and nothing about which branch was which, while the same map on the
    # canvas is colour-coded by branch. The rule is Coggle's and the canvas
    # already implements it; see `_map_branch_colors`.
    ribbed: set = set()
    lines: dict = {}
    if tree_parents:
        entry = whiteboard_repo.entry(db, board_id) if board_id else None
        lines = _line_looks(tree_parents, topics, _board_theme(entry), _board_settings(entry)[1])
        branch_colors = _map_branch_colors(tree_parents, own_colors, palette, rainbow)
        rows = [
            (
                x,
                y,
                kind,
                label,
                branch_colors.get(owner, colour),
                w,
                h,
                shape,
            )
            for (x, y, kind, label, colour, w, h, shape), owner in zip(
                rows, owners, strict=True
            )
        ]
        if calm:
            rows, ribbed = _calm_board(db, board_id, rows, owners, tree_parents, topics)
        #: A folded branch is one topic on the canvas, so it is one here: its topics keep the places they were
        #: folded at, which the rest of the map has since moved over.
        if away := _folded_away(topics, tree_parents):
            shown = [i for i, owner in enumerate(owners) if owner not in away]
            rows, owners = [rows[i] for i in shown], [owners[i] for i in shown]

    # Sample here rather than inside `_preview_items` so the edges can be
    # drawn against the *same* survivors: passing an already-sampled list
    # back through it is a no-op (anything at or under PREVIEW_POINTS is
    # kept whole), so nothing about the items changes.
    kept = _preview_sample([(row[0], row[1]) for row in rows])
    items = _preview_items([rows[i] for i in kept])
    return items, _preview_edges(parent_of, owners, kept, items, rows, ribbed, lines), _preview_aspect(rows, kept)


#: How many boards' thumbnails are remembered at once. The Library lists every
#: board in the notebook, so this only has to cover one screenful of cards
#: plus the dashboard's widget; a notebook with more boards than this simply
#: recomputes the ones that fell off the end.
PREVIEW_CACHE_LIMIT = 128

#: `key -> (items, edges, aspect)`, where the key carries a fingerprint of
#: everything the picture is drawn from (see `_preview_fingerprint`), so a
#: stale entry cannot be served: a changed board has a different key, and the
#: old entry ages out rather than being invalidated by hand.
_PREVIEW_CACHE = text_memo.Rows(PREVIEW_CACHE_LIMIT)

#: Hits and misses since the process started. Read by
#: `tests/test_board_preview.py`, which is the only way to assert a cache
#: works: the response is identical either way, which is the point of it.
PREVIEW_CACHE_STATS = {"hits": 0, "misses": 0}



def _preview_fingerprint(db: Session, board_id: int | None, stamps: list | None = None) -> tuple:
    """Everything a board's thumbnail depends on, as a cheap tuple.

    A count and a high-water mark per table, and the same pair for the *notes*
    the cards stand for: renaming a note changes a card's label with nothing on
    the board touched. Six indexed aggregates, against a scan of the board.
    The database's own identity is in the key too: the cache is module state,
    and two databases whose board 1 is empty would share an entry.
    """
    if stamps is None:
        stamps = whiteboard_repo.board_stamps(db, board_id)
    bind = db.get_bind()
    return (
        str(getattr(bind, "url", bind)),
        scope(db),
        board_id,
        tuple(stamps),
    )


def _drawn_settings(entry: Entry | None) -> str:
    """The board's own settings that change its picture and no row on it: the map's whole theme (font, text size,
    lines, boxes), the layout, the background, what each layer shows and numbering. Empty for a board that set none,
    so its stored picture keeps the fingerprint it was made under."""
    if entry is None:
        return ""
    layout = _board_settings(entry)[1]
    drawn = {
        "theme": _board_theme(entry),
        "layout": layout if layout != DEFAULT_BOARD_LAYOUT else "",
        "background": _board_background(entry),
        "hidden": [layer["id"] for layer in _board_layers(entry) if layer.get("hidden")],
        "numbered": _board_numbered(entry),
    }
    return json.dumps({k: v for k, v in drawn.items() if v}, sort_keys=True) if any(drawn.values()) else ""


def _preview_fields(db: Session, board_id: int | None, stamps: list | None = None) -> dict:
    """A board's three preview fields, ready to splat into `BoardOut`, from
    the cache when the board has not moved since it was last drawn.

    **Why this is cached at all**: the Library rebuilds every board's
    thumbnail on every visit, and a thumbnail is a full scan of the board,
    for a picture that changes only when the board does.
    """
    #: The map's palette is in the key (decision 8): picking one changes the
    #: board's settings and no row on it, so a key of the rows alone would
    #: serve the old colours until something else on the board moved.
    entry = whiteboard_repo.entry(db, board_id) if board_id else None
    look, palette, rainbow, calm = _preview_look(entry)
    key = (*_preview_fingerprint(db, board_id, stamps), look, rainbow, _drawn_settings(entry))
    drawn_at = board_thumbs.sizes_stamp(deps.get_config().data_dir, board_id or DEFAULT_BOARD_THUMB_ID)
    cached = _PREVIEW_CACHE.get((*key, drawn_at))
    if cached is not None:
        PREVIEW_CACHE_STATS["hits"] += 1
        items, edges, aspect = cached
    else:
        PREVIEW_CACHE_STATS["misses"] += 1
        items, edges, aspect = _board_preview(db, board_id, palette, rainbow, calm)
        _PREVIEW_CACHE.put((*key, drawn_at), (items, edges, aspect))
    #: The default board has no id: its file is stored under 0, the id the client sends for it.
    stored = board_thumbs.stored_looks(deps.get_config().data_dir, board_id or DEFAULT_BOARD_THUMB_ID)
    # Labels are read only for a board that has a stored picture to compare.
    now = _thumb_fp(db, key) if stored else None
    looks = [look for look, fp in stored.items() if fp == now]
    # Copied: the cached lists are shared with every later caller.
    return {
        "preview_items": [dict(item) for item in items],
        "preview_edges": [dict(edge) for edge in edges],
        "preview_aspect": aspect,
        "thumb_v": now if looks else None,
        "thumb_looks": looks,
    }


def _thumb_fp(db: Session, key: tuple) -> str:
    """The fingerprint a raster thumbnail is stored against: the cache key
    without the database identity, so it survives a restart.

    The cards' note stamp (`max(Entry.updated_at)`) is swapped for the labels
    the picture actually shows. That stamp moves on any write to a note (a
    body edit, a pin, the janitor re-filing it, a tag), none of which changes
    a card's title, so every such write retired the stored picture (the owner,
    INBOX 1418: "the default board thumbnail keeps getting deleted"). The
    preview cache key keeps the stamp: its miss path is what reads the notes.
    """
    scope = key[2]
    stamps = key[3][:3]
    notes = whiteboard_repo.card_notes(db, scope)
    #: A picture stored while cards still showed a private note's words is retired.
    labels = [_card_label(entry) for entry in notes] + ["masked" for entry in notes if entry.is_private][:1]
    # "looks": a picture kept before there was one per look is retired.
    drawn = (key[6],) if key[6] else ()  # the theme, rainbow included
    return board_thumbs.fingerprint_hash((key[1], scope, stamps, key[4], tuple(labels), "looks", *drawn))


#: The default board is the one board with no note, so no id to name it by in
#: a URL or a file: its thumbnail travels as board 0 (the owner, 2026-10-26:
#: "the default board doesnt get a thumbnail": the client skipped a falsy id).
DEFAULT_BOARD_THUMB_ID = 0


def _thumb_board(db: Session, board_id: int) -> None:
    if board_id != DEFAULT_BOARD_THUMB_ID:
        _board_entry(db, board_id)


def _thumb_writable(db: Session, board_id: int) -> None:
    """A thumbnail PUT is a write: a binned board answers the bin guard's 409
    (audit 1031 row 2a), where a read of it keeps its 404."""
    if board_id != DEFAULT_BOARD_THUMB_ID:
        BOARDS.writable(db, board_id)


def _current_thumb_fp(db: Session, board_id: int) -> str:
    entry = whiteboard_repo.entry(db, board_id) if board_id > 0 else None
    look, _, rainbow, _ = _preview_look(entry)
    scope = board_id if board_id != DEFAULT_BOARD_THUMB_ID else None
    return _thumb_fp(db, (*_preview_fingerprint(db, scope), look, rainbow, _drawn_settings(entry)))


def _tells_a_private_note(db: Session, board_id: int, fp: str) -> bool:
    """A picture drawn before one of the board's notes was made private."""
    notes = whiteboard_repo.card_notes(db, board_id or None)
    return any(note.is_private for note in notes) and fp != _current_thumb_fp(db, board_id)


@router.get("/boards/{board_id}/thumbnail/state")
def thumbnail_state(board_id: int, look: board_thumbs.Look = "light", db: Session = Depends(get_session)) -> dict:
    """What the client needs to decide whether to draw a thumbnail: the
    board's fingerprint now and the one the stored thumbnail in this look was drawn at."""
    _thumb_board(db, board_id)
    return {
        "fp": _current_thumb_fp(db, board_id),
        "stored": board_thumbs.stored_looks(deps.get_config().data_dir, board_id).get(look),
    }


#: A topic's drawn `[width, height]` in board units.
_DrawnSize = tuple[Annotated[float, Field(gt=0, le=4000)], Annotated[float, Field(gt=0, le=4000)]]


class ThumbnailSizes(BaseModel):
    sizes: dict[int, _DrawnSize] = Field(max_length=5000)


@router.put("/boards/{board_id}/thumbnail/sizes")
def put_thumbnail_sizes(board_id: int, body: ThumbnailSizes, db: Session = Depends(get_session)) -> dict:
    """The sizes the page drew a map's topics at, for the thumbnail the server draws. Sizes already held for
    topics not sent (off screen, so not measured) are kept while their data is unchanged."""
    _thumb_writable(db, board_id)
    data_dir = deps.get_config().data_dir
    held = board_thumbs.load_sizes(data_dir, board_id)
    theme = _board_theme(whiteboard_repo.entry(db, board_id) if board_id else None)
    kept = {}
    for obj in whiteboard_repo.objects_by_id(db, board_id or None):
        stamp = _data_hash(_object_data(obj), theme)
        if obj.id in body.sizes:
            kept[obj.id] = [*(round(side, 1) for side in body.sizes[obj.id]), stamp]
        elif obj.id in held and held[obj.id][2] == stamp:
            kept[obj.id] = held[obj.id]
    board_thumbs.save_sizes(data_dir, board_id, kept)
    return {"kept": len(kept)}


@router.put("/boards/{board_id}/thumbnail")
async def put_thumbnail(
    board_id: int,
    request: Request,
    fp: str = Query(...),
    look: board_thumbs.Look = "light",
    db: Session = Depends(get_session),
) -> dict:
    #: The lookup and the write go to the thread pool, and the body grows in a
    #: bytearray (audit 1028 K18): in the event loop they stalled every other
    #: request while a board list's thumbnails came in.
    await run_in_threadpool(_thumb_writable, db, board_id)
    if not board_thumbs.valid_fp(fp):
        raise HTTPException(status_code=422, detail="That thumbnail version is not valid.")
    declared = int(request.headers.get("content-length") or 0)
    if declared > board_thumbs.MAX_BYTES:
        raise HTTPException(status_code=413, detail="That thumbnail is too large.")
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > board_thumbs.MAX_BYTES:
            raise HTTPException(status_code=413, detail="That thumbnail is too large.")
    if await run_in_threadpool(_tells_a_private_note, db, board_id, fp):
        raise HTTPException(status_code=409, detail="The board changed while its thumbnail was drawn.")
    body = bytes(data)
    mime = board_thumbs.sniff(body)
    if mime is None:
        raise HTTPException(status_code=415, detail="A thumbnail must be a WebP or JPEG image.")
    await run_in_threadpool(board_thumbs.save, deps.get_config().data_dir, board_id, fp, mime, body, look)
    return {"fp": fp, "bytes": len(body)}


#: Served under `/media` because an `<img src>` cannot send the auth header and
#: the media cookie is scoped to `/media` and `/files`; app.py includes this
#: router behind `require_unlock_media`, the same gate `/media/{filename}` has.
media_router = APIRouter(tags=["whiteboard"])


@media_router.get("/media/board-thumb/{board_id}")
def get_thumbnail(
    board_id: int,
    request: Request,
    v: str | None = None,
    look: board_thumbs.Look = "light",
    db: Session = Depends(get_session),
):
    """The stored thumbnail. The `?v=` URL is immutable (a new fingerprint is a
    new URL), so it is cached for a year; without it the ETag still answers 304."""
    _thumb_board(db, board_id)
    found = board_thumbs.find(deps.get_config().data_dir, board_id, look)
    if found is None:
        raise HTTPException(status_code=404, detail="That board has no thumbnail yet.")
    path, fp, mime = found
    if _tells_a_private_note(db, board_id, fp):
        board_thumbs.forget(deps.get_config().data_dir, [board_id])
        raise HTTPException(status_code=404, detail="That board has no thumbnail yet.")
    etag = f'"{look}-{fp}"'
    headers = {
        "ETag": etag,
        "Cache-Control": "private, max-age=31536000, immutable"
        if v == fp
        else "private, max-age=0, must-revalidate",
    }
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=headers)
    return Response(content=path.read_bytes(), media_type=mime, headers=headers)
