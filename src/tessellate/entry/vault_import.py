"""What an Obsidian vault holds besides its words: a page's name, its canvases and its loose files.

In Obsidian the file name *is* the title, a `.canvas` file is a board (the open JSON Canvas format), and a picture or a
PDF can sit in a folder with no page pointing at it. All three were lost on the way in. Pure readers: the rows are made
by `api/vault_whole.py`, which owns the Library's upload rules.
"""

from __future__ import annotations

import json
import math
import posixpath
import re

from tessellate.core import zipread
from tessellate.entry import properties
from tessellate.entry.import_types import _with_title

CANVAS = ".canvas"
#: A name Obsidian gave because the person gave none.
_NO_NAME = re.compile(r"untitled(?: \d+)?", re.IGNORECASE)
#: The format's six preset colours, by number, as this app's own sticky papers and lines read them.
PRESETS = {"1": "#e03131", "2": "#e8590c", "3": "#f2c037", "4": "#2f9e44", "5": "#1098ad", "6": "#7048e8"}
#: What a canvas line with no colour is drawn in here, so it goes out with none.
LINE_COLOUR = "#888888"
_HEX = re.compile(r"#[0-9a-fA-F]{6}")
#: The middle of each side of a box, as a connector's anchor.
SIDES = {"left": (0.0, 0.5), "right": (1.0, 0.5), "top": (0.5, 0.0), "bottom": (0.5, 1.0)}
#: Further out than this is a damaged file, not a place on a board.
_FAR = 1_000_000.0
_MAX_ITEMS = 5000


def _said_once(body: str) -> str:
    """Without a `title:` the page's own heading repeats: it was drawn as a property under the same words."""
    end = properties.block_end(body)
    title = " ".join((properties.read_block(body).get("title") or [""])[0].split()) if end else ""
    heading = re.match(r"#{1,6}\s+(.+)", body[end:].lstrip())
    return properties.drop_title(body) if title and heading and heading[1].strip().casefold() == title.casefold() else body


def without_sidecars(files: list[tuple[str, bytes]], manifest: str, made: str) -> tuple[list[tuple[str, bytes]], dict[str, str]]:
    """The folder this app exports, read as the vault it also is: its bookkeeping (`export_folder`'s `.json` beside each
    page, board and picture, and the manifest) is left, or fifteen of them were filed in the Library. With it, what each
    file of its `media` folder is called: there it has the name it is stored by."""
    names = {name for name, _ in files}
    roots = {posixpath.dirname(name) for name, data in files if posixpath.basename(name) == manifest and said(data, "format") == made}
    if not roots:
        return files, {}
    called = {name[:-5]: was for name, data in files if posixpath.dirname(name) in {posixpath.join(root, "media") for root in roots}
              and name.endswith(".json") and isinstance(was := said(data, "original_name"), str) and was}

    def kept(name: str) -> bool:
        stem, ext = posixpath.splitext(name)
        ours = any(name.startswith(f"{root}/" if root else "") and not name[len(root):].lstrip("/").startswith(("notes/", "attachments/")) for root in roots)
        return ext != ".json" or not (ours or f"{stem}.md" in names)

    return [(name, data) for name, data in files if kept(name)], called


def said(data: bytes, field: str) -> object:
    """One field of a small `.json`; one still on disk or in a zip is read here."""
    try:
        read = json.loads(data if isinstance(data, bytes) else b"".join(zipread.steps(data)))
    except ValueError:
        return None
    return read.get(field) if isinstance(read, dict) else None


def unnamed(stem: str) -> bool:
    """A file name that names nothing: Obsidian's "Untitled", "Untitled 2"."""
    return not stem.strip() or _NO_NAME.fullmatch(stem.strip()) is not None


def titled(stem: str, body: str) -> str:
    """The page's words under its file name, which is its title in Obsidian. A page that opens with a first-level heading or
    carries a `title:` names itself (a `##` opens a section, not the page), and so does one Obsidian called Untitled: those are left as written."""
    body = properties.lift_title(_said_once(body)).strip()
    end = properties.block_end(body)
    block, words = body[:end], body[end:].strip()
    if unnamed(stem) or re.match(r"#\s", words) or words.lstrip("# ").partition("\n")[0].strip().casefold() == stem.strip().casefold():
        return body
    return f"{block}{_with_title(stem.strip(), words)}".strip()


def _number(value: object, default: float, least: float = -_FAR) -> float:
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default
    return min(_FAR, max(least, number)) if math.isfinite(number) else default


def _colour(value: object) -> str | None:
    text = str(value or "")
    return PRESETS.get(text) or (text if _HEX.fullmatch(text) else None)


def _text(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""


def _shape(node: dict) -> dict | None:
    """One node: `{id, kind: text|file|link|frame, words, colour, x, y, width, height}`."""
    kind = {"group": "frame"}.get(str(node.get("type")), str(node.get("type")))
    words = {"text": node.get("text"), "file": node.get("file"), "link": node.get("url"), "frame": node.get("label")}
    if kind not in words or not isinstance(node.get("id"), str):
        return None
    said = _text(words[kind])
    if not said and kind != "frame":
        return None
    return {"id": node["id"], "kind": kind, "words": said, "colour": _colour(node.get("color")),
            "x": _number(node.get("x"), 0.0), "y": _number(node.get("y"), 0.0),
            "width": _number(node.get("width"), 250.0, 20.0), "height": _number(node.get("height"), 120.0, 20.0)}


def _line(edge: dict, known: set[str]) -> dict | None:
    if edge.get("fromNode") not in known or edge.get("toNode") not in known:
        return None
    return {"from": edge["fromNode"], "to": edge["toNode"], "label": _text(edge.get("label"))[:200], "colour": _colour(edge.get("color")),
            "from_side": edge.get("fromSide") if edge.get("fromSide") in SIDES else None,
            "to_side": edge.get("toSide") if edge.get("toSide") in SIDES else None,
            #: The format's own defaults: no arrow where it starts, one where it ends.
            "from_arrow": edge.get("fromEnd") == "arrow", "to_arrow": edge.get("toEnd", "arrow") == "arrow"}


def _rows(data: bytes) -> tuple[list[dict], list[dict]] | None:
    """The file's nodes and edges; one just made is empty, or holds neither."""
    try:
        read = json.loads(data.decode("utf-8-sig") or "{}")
    except (ValueError, RecursionError):
        return None
    lists = [read.get(part) or [] for part in ("nodes", "edges")] if isinstance(read, dict) else [None]
    if not all(isinstance(rows, list) for rows in lists):
        return None
    nodes, edges = ([row for row in rows[:_MAX_ITEMS] if isinstance(row, dict)] for rows in lists)
    return nodes, edges


def canvas(name: str, data: bytes) -> dict | None:
    """A `.canvas` file as `{key, title, shapes, lines}`, or None when it is not one. Groups come first, so they lie
    under what they hold."""
    rows = _rows(data)
    if rows is None:
        return None
    nodes, edges = rows
    shapes = [shape for shape in map(_shape, nodes) if shape]
    known = {shape["id"] for shape in shapes}
    return {"key": name, "title": posixpath.splitext(posixpath.basename(name))[0].strip() or "Untitled board",
            "shapes": sorted(shapes, key=lambda shape: shape["kind"] != "frame"),
            "lines": [line for line in (_line(edge, known) for edge in edges) if line]}


def canvases(files: list[tuple[str, bytes]], skipped: list[str]) -> list[dict]:
    """Every canvas of the vault; one that cannot be read is named in `skipped`."""
    out = []
    for name, data in files:
        if name.lower().endswith(CANVAS):
            board = canvas(name, data)
            if board is None:
                skipped.append(f"{name}: not a canvas that can be read")
            else:
                out.append(board)
    return out


def find(target: str, names: dict[str, str]) -> str | None:
    """The vault file a canvas names: by its path from the top of the vault, else by its name (`index`)."""
    path = posixpath.normpath(target).lower()
    return names.get(path) or names.get(posixpath.basename(path))


def index(names: list[str]) -> dict[str, str]:
    """Every way a canvas may name a file, lower case: its path, its path less the vault's own folder, its name."""
    out: dict[str, str] = {}
    for name in names:
        out[name.lower()] = name
    for name in names:
        out.setdefault(name.lower().partition("/")[2] or name.lower(), name)
    for name in names:
        out.setdefault(posixpath.basename(name).lower(), name)
    return out
