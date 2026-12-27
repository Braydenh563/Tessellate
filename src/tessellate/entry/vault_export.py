"""The folder export as a vault: what another app needs to open it whole.

Obsidian and its kin know a page by its file name, a folder by its path and a board by its `.canvas` (the open JSON
Canvas format). `export_folder` writes the rows; here are the names, the links that find them and the canvases. The
sidecar's words win on the way back in while the reading copy is as written, so its links may say the file's name where
the note says its own; a copy edited since (`stamp`) is the newer word, and its links are turned back (`unlinked`).
"""

from __future__ import annotations

import hashlib
import json
import posixpath
import re
from dataclasses import dataclass
from typing import Callable, Iterable

from tessellate.entry import manager, manager_wiki, vault_import
from tessellate.entry.manager_text import WIKI_LINK
from tessellate.search.plain_line import plain_line

#: A separator in the words is one in the name ("Tiles: which", "AC/DC", "10:30"); the rest cannot be in a file's name on
#: every system, or (`#^[]|`) in a link.
_CLOCK = re.compile(r"(?<=\d):(?=\d)")
_COLON = re.compile(r"\s*:\s+|\s+/\s+")
_JOIN = re.compile(r"[/\\:|]+")
_DROP = re.compile(r'[*?"<>#^\[\]\x00-\x1f\x7f]+')
#: Names Windows keeps for devices, whatever follows the dot.
_DEVICE = re.compile(r"(?:con|prn|aux|nul|com\d|lpt\d)(?:\..*)?", re.IGNORECASE)
_ADDRESS = re.compile(r"https?://\S+")
MOST = 80
#: Binned notes, never silently dropped.
BIN_FOLDER = "_recycle-bin"
_CODE = re.compile(r"(```.*?(?:```|\Z)|~~~.*?(?:~~~|\Z)|`[^`\n]+`)", re.DOTALL)
#: A card with no size of its own is drawn at the app's.
_SIZE = {"node": (240, 160), "topic": (180, 48)}


def file_title(words: str, fallback: str = "Untitled") -> str:
    """The first line as a file's name on Windows, macOS and Linux."""
    said = plain_line(manager_wiki.opening_name(words))
    said = _DROP.sub(" ", _JOIN.sub("-", _COLON.sub(" - ", _CLOCK.sub(".", said))))
    said = " ".join(said.split())
    if len(said) > MOST:
        said = said[:MOST].rsplit(" ", 1)[0]
    said = said.strip(" .-") or fallback
    return f"{said} note" if _DEVICE.fullmatch(said) else said


class Names:
    """Each file its own name across the whole folder, so `[[Name]]` means one of them."""

    def __init__(self, folders: Iterable[str] = ()) -> None:
        self._taken: set[str] = set()
        #: A note beside a folder of its own name would read as that folder's note (its attachments sit in it).
        self._folders = {path.casefold() for path in folders}

    def give(self, words: str, folder: str = "", fallback: str = "Untitled") -> str:
        title, n = file_title(words, fallback), 1
        name = title
        while name.casefold() in self._taken or f"{folder}/{name}".casefold() in self._folders:
            n += 1
            name = f"{title} ({n})"
        self._taken.add(name.casefold())
        return name


def file_name(name: str, suffix: str = "") -> str:
    """A file's own name as every system and a link can carry it, ending in `suffix` when one is given."""
    base = posixpath.basename((name or "").replace("\\", "/"))
    stem, ext = posixpath.splitext(_DROP.sub("", _JOIN.sub("", base)).strip(" ."))
    if suffix and ext.lower() != suffix.lower():
        stem, ext = stem + ext, suffix
    stem, ext = stem[:100].strip(" .") or "file", ext[:20]
    return f"{stem} file{ext}" if _DEVICE.fullmatch(stem) else f"{stem}{ext}"


class Shelf:
    """Where each attached file and Library picture goes: once, under its own name. Two of one name are one file when
    their bytes are the same, and are numbered apart when they differ."""

    def __init__(self, taken: Iterable[str] = ()) -> None:
        self._taken = {name.casefold() for name in taken}
        self._held: dict[str, list] = {}

    def reserve(self, names: Iterable[str]) -> None:
        """Names that are a page's already: a link by name must not open a file instead."""
        self._taken.update(name.casefold() for name in names)

    def place(self, folder: str, wanted: str, digest: Callable[[], str | None]) -> tuple[str, bool]:
        """The member for the file `wanted`, and whether it is new. `digest` is asked only when two share a name."""
        held = self._held.setdefault(wanted.casefold(), [])
        mine = digest() if held else None
        for other in held:
            other[2] = other[2] or other[1]()
            if mine is not None and other[2] == mine:
                return other[0], False
        stem, ext = posixpath.splitext(wanted)
        name, n = wanted, 1
        while name.casefold() in self._taken:
            n += 1
            name = f"{stem} ({n}){ext}"
        self._taken.add(name.casefold())
        held.append([f"{folder}{name}", digest, mine])
        return held[-1][0], True


def note_name(names: Names, words: str, folder: str = "", *, private: bool = False) -> str:
    """A name shows with the vault locked, so a private note's says nothing of it."""
    return names.give(manager.PRIVATE_LABEL if private else words, folder)


def folder_path(category: str | None) -> str:
    """`Projects/Kitchen` as two folders, each a name a disk can hold."""
    parts = [file_title(part, "") for part in str(category or "").split("/")]
    return "/".join(part for part in parts if part) or "Uncategorised"


def folders_above(paths: Iterable[str]) -> set[str]:
    """Every folder on the way to each."""
    return {path[:at] for path in paths for at in [i for i, ch in enumerate(path) if ch == "/"] + [len(path)]}


@dataclass
class Row:
    """One file to come: what it is, where it goes, the words it is called by, and whether a link may mean it."""

    kind: str
    id: int
    folder: str
    words: str
    private: bool = False
    linkable: bool = True
    board: bool = False
    #: The file it came in as, a name of its own for a link (`vault_matches`).
    source: str = ""
    binned: bool = False


def note_row(entry, folder: str, *, board: bool = False) -> Row:  # noqa: ANN001
    words = "" if entry.is_private else entry.content or ""
    return Row("note", entry.id, folder, words, bool(entry.is_private), not (entry.is_private or entry.is_deleted), board, entry.source_path or "", bool(entry.is_deleted))


class Files:
    """Each row's path without its suffix, and the way from a link's words to that file."""

    def __init__(self, session, rows: list[Row], media: dict[str, str] | None = None) -> None:  # noqa: ANN001
        """`media`: each Library picture's stored name to what the folder calls it."""
        self.session, self.media = session, media or {}
        names = Names(folders_above({row.folder for row in rows if row.kind == "note" and not row.board}))
        self.base: dict[tuple[str, object], str] = {}
        self.boards = {row.id for row in rows if row.board}
        #: What a link may say, where one file alone answers to it; two that do are the resolver's to choose between.
        self._said: dict[str, int] = {}
        self._shared: set[str] = set()
        for row in sorted(rows, key=lambda row: row.binned):  # a binned note never has the name a live one needs
            self.base[row.kind, row.id] = f"{row.folder}/{note_name(names, row.words, row.folder, private=row.private)}"
            if row.linkable:
                for said in {manager_wiki.wiki_opening(row.words), posixpath.splitext(posixpath.basename(row.source))[0].lower()}:
                    if self._said.setdefault(said, row.id) != row.id:
                        self._shared.add(said)
        for said in self._shared:
            del self._said[said]

    def named(self, target: str, whole: bool = False) -> str | None:
        """The file a `[[target]]` opens, as another app names it. `whole`: only when those words are all of its name."""
        key = target.lower()
        if whole and key not in self._said and key not in self._shared:
            return None
        if key not in self._said:
            found = manager_wiki.find_by_wiki_name(self.session, target)
            self._said[key] = found.id if found else 0
        base = self.base.get(("note", self._said[key]))
        return base and posixpath.basename(base) + (vault_import.CANVAS if self._said[key] in self.boards else "")

    def path_of(self, kind: str, ref: object) -> str | None:
        """What a canvas shows a card of, from the top of the folder."""
        if kind == "media":
            return f"media/{self.media[ref]}" if ref in self.media else None
        base = self.base.get((kind, ref))
        return base and base + (vault_import.CANVAS if kind == "note" and ref in self.boards else ".md")


# --- the links -----------------------------------------------------------------------


def linked(text: str, named: Callable[..., str | None]) -> str:
    """The words with each `[[link]]` naming the file. `named(target)`: the file's name, or None when nothing is there."""
    def swap(match: re.Match) -> str:
        inner = match[1]
        whole, _, shown = inner.partition("|")
        target, hash_, part = whole.partition("#")
        name = named(target.strip())
        if hash_ and (own := named(whole.strip(), whole=True)):  # "C# notes" is a name, not a part of "C"
            name, target, hash_, part = own, whole, "", ""
        if name is None or name.casefold() == target.strip().casefold():
            return match[0]
        embed = match.string[: match.start()].endswith("!")
        label = shown or ("" if embed else whole.strip())
        return f"[[{name}{hash_}{part}{'|' + label if label else ''}]]"

    pieces = _CODE.split(text)
    return "".join(piece if i % 2 else WIKI_LINK.sub(swap, piece) for i, piece in enumerate(pieces))


def unlinked(text: str, own: str, titles: dict[str, str]) -> str:
    """`linked`, turned back: each file named says its note again. `titles`: the file's name, lower-cased, to the note's;
    `own`: the note's own file, whose folder holds its attachments."""
    def swap(match: re.Match) -> str:
        whole, bar, shown = match[1].partition("|")
        target, hash_, part = whole.partition("#")
        name = target[len(own) + 1:] if target.startswith(f"{own}/") else titles.get(posixpath.basename(target).strip().lower(), target)
        whole = f"{name}{hash_}{part}"
        return f"[[{whole}{bar + shown if shown != whole else ''}]]"

    pieces = _CODE.split(text)
    return "".join(piece if i % 2 else WIKI_LINK.sub(swap, piece) for i, piece in enumerate(pieces))


def stamp(copy: str) -> str:
    """The reading copy as written, whatever an editor does to its line ends."""
    return hashlib.sha256("\n".join(line.rstrip() for line in copy.splitlines()).strip().encode()).hexdigest()[:16]


# --- the canvases --------------------------------------------------------------------


def _data(row: dict) -> dict:
    data = row.get("data")
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except ValueError:
            data = None
    return data if isinstance(data, dict) else {}


def _table(cells: list) -> str:
    rows = [[" ".join(str(cell).split()).replace("|", "\\|") for cell in row] for row in cells if isinstance(row, list)]
    lines = [f"| {' | '.join(row)} |" for row in rows]
    return "\n".join([*lines[:1], f"| {' | '.join('---' for _ in rows[0])} |", *lines[1:]]) if rows else ""


def _words(data: dict, *keys: str) -> str:
    return next((str(data[key]).strip() for key in keys if data.get(key)), "")


def _text(data: dict) -> str:
    if isinstance(data.get("cells"), list):
        return _table(data["cells"])
    if data.get("mermaid"):
        return f"```mermaid\n{data['mermaid']}\n```"
    return _words(data, "content", "alt")


def _shown(kind: str, data: dict, file_of: Callable[[str, object], str | None]) -> dict | None:
    """What one shape is in the format's four kinds; None for one with nothing to show there."""
    if kind == "frame":
        return {"type": "group", "label": _words(data, "content", "name")}
    at = file_of("media", posixpath.basename(str(data.get("url") or ""))) if kind == "image" else file_of(kind, data.get("ref_id"))
    if at:
        return {"type": "file", "file": at}
    if kind == "link" and _ADDRESS.fullmatch(str(data.get("url") or "")):
        return {"type": "link", "url": data["url"]}
    words = _text(data)
    if _ADDRESS.fullmatch(words):  # an address alone is a page to open, in the format's own kind
        return {"type": "link", "url": words}
    return {"type": "text", "text": words} if words else None


def _colour(data: dict) -> dict:
    colour = data.get("border_color") or data.get("bg") or data.get("color")
    by_hex = {value: key for key, value in vault_import.PRESETS.items()}
    return {"color": by_hex.get(colour, colour)} if isinstance(colour, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", colour) else {}


def _box(row: dict, size: tuple[int, int]) -> dict:
    return {"x": round(row.get("x") or 0), "y": round(row.get("y") or 0),
            "width": round(row.get("width") or size[0]), "height": round(row.get("height") or size[1])}


def _side(anchor: object) -> str | None:
    if not isinstance(anchor, dict) or not all(isinstance(anchor.get(k), (int, float)) for k in ("x", "y")):
        return None
    return min(vault_import.SIDES, key=lambda s: (vault_import.SIDES[s][0] - anchor["x"]) ** 2 + (vault_import.SIDES[s][1] - anchor["y"]) ** 2)


def _cap(cap: object) -> str:
    return "none" if cap in (None, "none") else "arrow"


def _line(i: int, sketch: dict) -> dict:
    ends, data = sketch.get("ends") or {}, _data(sketch)
    start, end = (f"{ends[side][0]}-{ends[side][1]}" if side in ends else "" for side in ("source", "target"))
    said = {"fromSide": _side(data.get("sourceAnchor")), "toSide": _side(data.get("targetAnchor")), "label": _words(data, "label")}
    return {"id": f"line-{i}", "fromNode": start, "toNode": end, "fromEnd": _cap(data.get("startCap")), "toEnd": _cap(data.get("endCap")),
            **{key: value for key, value in said.items() if value},
            #: The colour a canvas line came in with, or was given; the importer's own default is no colour.
            **(_colour(data) if data.get("color") != vault_import.LINE_COLOUR else {})}


def _edges(drawn: dict, there: set[str]) -> list[dict]:
    """The board's lines, and a map's branches, between things the canvas holds."""
    lines = [_line(i, sketch) for i, sketch in enumerate(drawn.get("sketches") or [])]
    lines += [{"id": f"branch-{i}", "fromNode": f"object-{row.get('parent_id')}", "toNode": f"object-{i}", "toEnd": "none"}
              for i, row in enumerate(drawn.get("objects") or [])]
    return [line for line in lines if line["fromNode"] in there and line["toNode"] in there]


def canvas(drawn: dict, file_of: Callable[[str, object], str | None]) -> str:
    """A board's cards, words, pictures, frames and lines in JSON Canvas. Ink has no place in the format; the sidecar
    beside this file keeps it. `file_of(kind, id or name)`: the folder's own path for it."""
    nodes = []
    for i, row in enumerate(drawn.get("nodes") or []):
        if at := file_of("note", row.get("entry_id")):
            nodes.append((row.get("z") or 0, {"id": f"node-{i}", "type": "file", "file": at, **_box(row, _SIZE["node"])}))
    for i, row in enumerate(drawn.get("objects") or []):
        data = _data(row)
        shown = _shown(str(row.get("kind")), data, file_of)
        if shown is not None:
            size = _SIZE["topic" if row.get("kind") == "topic" else "node"]
            nodes.append((row.get("z") or 0, {"id": f"object-{i}", **shown, **_box(row, size), **_colour(data)}))
    #: Drawn in the order written: a frame first, under what it holds.
    nodes.sort(key=lambda pair: (pair[1]["type"] != "group", pair[0]))
    listed = [node for _, node in nodes]
    return json.dumps({"nodes": listed, "edges": _edges(drawn, {node["id"] for node in listed})}, ensure_ascii=False, indent=1)
