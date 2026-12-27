"""Board thumbnails: one small WebP or JPEG per board, kept as a file.

The client renders the board to a ~480px image when edits settle and PUTs it;
the file name carries the board id, the look, the fingerprint it was drawn at
and the type, so a path is built from integers and a fixed alphabet and never
from request text. Only the newest thumbnail per board and look is kept.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
from collections.abc import Callable
from pathlib import Path
from typing import Literal, get_args

#: A thumbnail is meant to be ~20 KB; 64 KB is the ceiling a client may send.
MAX_BYTES = 64 * 1024
_FP = re.compile(r"^[0-9a-f]{16}$")
_EXT = {"image/webp": "webp", "image/jpeg": "jpg"}
_MIME = {v: k for k, v in _EXT.items()}


def _unset_data_dir() -> Path:
    raise RuntimeError("board_thumbs.data_dir_source not set")


#: Where the data folder is read from. core/deps.py sets it: this module does not import deps (a cycle).
#: Unset it raises: a private board's thumbnail must never land in the working folder.
data_dir_source: Callable[[], Path] = _unset_data_dir


def thumb_dir(data_dir: Path) -> Path:
    return data_dir / "board-thumbs"


def fingerprint_hash(parts: tuple) -> str:
    """A stable 16-hex digest of a preview fingerprint (no database identity)."""
    return hashlib.sha1(repr(parts).encode("utf-8")).hexdigest()[:16]


def valid_fp(fp: str) -> bool:
    return bool(_FP.match(fp or ""))


def sniff(data: bytes) -> str | None:
    """The mime type by magic bytes, or None; the declared type is never trusted."""
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    return None


#: A picture is kept per look, as the board showed in it (L-whiteboard-2503): one picture for both was a white
#: card in a dark Library, or a black one in a light Library.
Look = Literal["light", "dark"]


def save(data_dir: Path, board_id: int, fp: str, mime: str, data: bytes, look: Look = "light") -> None:
    folder = thumb_dir(data_dir)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{int(board_id)}-{look}-{fp}.{_EXT[mime]}"
    tmp = target.with_suffix(".tmp")
    tmp.write_bytes(data)
    tmp.replace(target)
    #: The other look's picture stays while it is of the same board state.
    twins = {f"{int(board_id)}-{other}-{fp}" for other in get_args(Look) if other != look}
    for old in folder.glob(f"{int(board_id)}-*"):
        if old != target and old.stem not in twins and old.suffix != ".json":
            old.unlink(missing_ok=True)


def _kept(data_dir: Path, board_id: int) -> dict[str, tuple[Path, str, str]]:
    """Each look's stored thumbnail as `(path, fingerprint, mime)`."""
    kept = {}
    for path in thumb_dir(data_dir).glob(f"{int(board_id)}-*"):
        stem, _, ext = path.name.rpartition(".")
        look, _, fp = stem.partition("-")[2].rpartition("-")
        if look in get_args(Look) and ext in _MIME and valid_fp(fp):
            kept[look] = (path, fp, _MIME[ext])
    return kept


def find(data_dir: Path, board_id: int, look: Look = "light") -> tuple[Path, str, str] | None:
    """`(path, fingerprint, mime)` of the stored thumbnail in this look, if any."""
    return _kept(data_dir, board_id).get(look)


def stored_looks(data_dir: Path, board_id: int) -> dict[str, str]:
    """The fingerprint each look's stored thumbnail was drawn at."""
    kept = _kept(data_dir, board_id)
    #: In the looks' own order: a folder lists its files in any.
    return {look: kept[look][1] for look in get_args(Look) if look in kept}


def _sizes_path(data_dir: Path, board_id: int) -> Path:
    return thumb_dir(data_dir) / f"{int(board_id)}-sizes.json"


def load_sizes(data_dir: Path, board_id: int) -> dict[int, list]:
    """Each topic's size as the page drew it, `{id: [width, height, hash of its data then]}`: a thumbnail drawn
    by the server cannot measure text, marks or a date chip (L-mindmap-6650)."""
    try:
        stored = json.loads(_sizes_path(data_dir, board_id).read_text(encoding="utf-8"))
        return {int(key): value for key, value in stored.items()}
    except (OSError, ValueError, AttributeError):
        return {}


def save_sizes(data_dir: Path, board_id: int, sizes: dict[int, list]) -> None:
    """Written only when it changed, since its time is part of the preview's cache key."""
    if sizes == load_sizes(data_dir, board_id):
        return
    path = _sizes_path(data_dir, board_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(sizes, separators=(",", ":")), encoding="utf-8")
    tmp.replace(path)


def sizes_stamp(data_dir: Path, board_id: int) -> int:
    try:
        return _sizes_path(data_dir, board_id).stat().st_mtime_ns
    except OSError:
        return 0


def forget(data_dir: Path, board_ids: list[int]) -> None:
    for board_id in board_ids:
        try:
            for path in thumb_dir(data_dir).glob(f"{int(board_id)}-*"):
                path.unlink(missing_ok=True)
        except OSError as exc:
            logging.getLogger("tessellate.whiteboard").warning(
                "couldn't remove the thumbnail for board %d (%s)", int(board_id), type(exc).__name__
            )
