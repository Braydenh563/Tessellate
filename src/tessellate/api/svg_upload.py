"""The SVG half of `/media/upload` (L-whiteboard-202), kept out of the route so the route stays short."""

from __future__ import annotations

import io

from fastapi import HTTPException, UploadFile

from tessellate.core import svg_clean

MAX_SVG_BYTES = 5_000_000
#: The page matches this start to place a PNG drawn in the browser instead (`wbPlaceSvg`).
NOT_CLEANABLE = "That SVG could not be cleaned."


def prepare(file: UploadFile, suffix: str, board_only: bool, trust: bool) -> list[str] | None:
    """Swap the upload's stream for the cleaned (or, when trusted, the original) bytes; return what was taken out.

    `None` for anything that is not an SVG. An SVG is script-bearing markup to this server, so it is taken only as a
    board's picture, and only after it parses as one real SVG (the same check a trusted original has to pass).
    """
    if suffix != ".svg":
        return None
    if not board_only:
        raise HTTPException(status_code=415, detail="An SVG can only be placed on a board. Save it as a PNG first.")
    raw = file.file.read(MAX_SVG_BYTES + 1)
    if len(raw) > MAX_SVG_BYTES:
        raise HTTPException(status_code=413, detail=f"That SVG is larger than {MAX_SVG_BYTES // 1_000_000} MB.")
    try:
        kept, removed = svg_clean.clean_svg(raw)
    except svg_clean.SvgRefused as exc:
        raise HTTPException(status_code=415, detail=NOT_CLEANABLE) from exc
    if trust:
        if not svg_clean.is_wellformed_svg(raw):
            raise HTTPException(status_code=415, detail=NOT_CLEANABLE)
        kept, removed = raw, []
    file.file = io.BytesIO(kept)
    return removed
