"""One request for a lazy bundle's scripts (L-general-143).

The Library bundle is 88 files; each was its own request (176 with the
low-priority prefetch before it). `/bundle.js?f=a.js,b.js` answers with those
files, stripped as they are served singly, joined in the order asked, so the
page's classic-script scope sees exactly what the separate tags gave it.
Public static text like `/js/`, so no unlock gate; only names that are a file
in `frontend/js` are read."""

from __future__ import annotations

import gzip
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
_listing: dict[str, object] = {"stamp": None, "files": {}}


def _app_files() -> dict:
    """The app's scripts by name, read from the folder itself: a path served is
    one the listing gave, never one built from the query (CodeQL path-injection)."""
    folder = FRONTEND_DIR / "js"
    stamp = folder.stat().st_mtime_ns
    if _listing["stamp"] != stamp:
        _listing["files"] = {p.name: p for p in folder.iterdir() if p.is_file() and _NAME.match(p.name)}
        _listing["stamp"] = stamp
    return _listing["files"]  # type: ignore[return-value]


def _bundle(names: tuple[str, ...]) -> tuple[bytes, bytes]:
    files = _app_files()
    paths = [files[name] for name in names]
    key = (names, tuple(p.stat().st_mtime_ns for p in paths))
    held = _cache.get(key)
    if held is None:
        parts = [asset_strip.strip_for_path(p.name, p.read_bytes()) for p in paths]
        #: A newline and a semicolon between files: a file ending in a line comment or
        #: an unterminated statement must not swallow the next one's first token.
        body = b"\n;\n".join(parts)
        _cache.clear()
        held = _cache[key] = (body, gzip.compress(body, 9, mtime=0))
    return held


@router.get("/bundle.js", include_in_schema=False)
def bundle(request: Request, f: str = "") -> Response:
    names = tuple(f.split(","))
    if not f or len(names) > _MAX_FILES or not all(_NAME.match(n) for n in names):
        raise HTTPException(400, "That list of files is not valid.")
    if not all(n in _app_files() for n in names):
        raise HTTPException(404, "One of those files is not part of the app.")
    body, packed = _bundle(names)
    headers = {"Cache-Control": "public, max-age=31536000, immutable", "Vary": "Accept-Encoding"}
    if "gzip" in request.headers.get("accept-encoding", ""):
        headers["Content-Encoding"] = "gzip"
        body = packed
    return Response(body, media_type="application/javascript", headers=headers)
