"""One request for a lazy bundle's scripts (L-general-143).

The Library bundle is 88 files; each was its own request (176 with the
low-priority prefetch before it). `/bundle.js?f=a.js,b.js` answers with those
files, stripped as they are served singly, joined in the order asked, so the
page's classic-script scope sees exactly what the separate tags gave it.
Public static text like `/js/`, so no unlock gate; only names that are a file
in `frontend/js` are read."""

from __future__ import annotations

import gzip
import json
import re

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response

from tessellate.api import asset_strip
from tessellate.core import paths

FRONTEND_DIR = paths.bundle_root() / "frontend"
router = APIRouter()
_NAME = re.compile(r"^[A-Za-z0-9_-]+\.js$")
_MAX_FILES = 400
_cache: dict[tuple, tuple[bytes, bytes]] = {}


def _line_map(names: tuple[str, ...], parts: list[bytes]) -> bytes:
    """Each file's first line in the bundle, set on the page by the bundle itself.

    A stack frame in a bundle names the bundle, not the file; settings-body.js turns its line
    back into the file, to know which surface a window listener belongs to (L-general-152).
    """
    starts, line = [], 1
    for name, part in zip(names, parts):
        starts.append([line, name])
        line += part.count(b"\n") + 2
    return (
        b"\n;(window.bundleLines ||= new Map()).set(document.currentScript?.src, "
        + json.dumps(starts).encode()
        + b");\n"
    )


def _bundle(names: tuple[str, ...]) -> tuple[bytes, bytes]:
    folder = FRONTEND_DIR / "js"
    paths = [folder / name for name in names]
    key = (names, tuple(p.stat().st_mtime_ns for p in paths))
    held = _cache.get(key)
    if held is None:
        parts = [asset_strip.strip_for_path(p.name, p.read_bytes()) for p in paths]
        #: A newline and a semicolon between files: a file ending in a line comment or
        #: an unterminated statement must not swallow the next one's first token.
        body = b"\n;\n".join(parts) + _line_map(names, parts)
        _cache.clear()
        held = _cache[key] = (body, gzip.compress(body, 9, mtime=0))
    return held


@router.get("/bundle.js", include_in_schema=False)
def bundle(request: Request, f: str = "") -> Response:
    names = tuple(f.split(","))
    if not f or len(names) > _MAX_FILES or not all(_NAME.match(n) for n in names):
        raise HTTPException(400, "That list of files is not valid.")
    if not all((FRONTEND_DIR / "js" / n).is_file() for n in names):
        raise HTTPException(404, "One of those files is not part of the app.")
    body, packed = _bundle(names)
    headers = {"Cache-Control": "public, max-age=31536000, immutable", "Vary": "Accept-Encoding"}
    if "gzip" in request.headers.get("accept-encoding", ""):
        headers["Content-Encoding"] = "gzip"
        body = packed
    return Response(body, media_type="application/javascript", headers=headers)
