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
from collections import OrderedDict

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response

from tessellate.api import asset_strip
from tessellate.core import paths

FRONTEND_DIR = paths.bundle_root() / "frontend"
router = APIRouter()
_NAME = re.compile(r"^[A-Za-z0-9_-]+\.js$")
_MAX_FILES = 400
#: Lists kept, most recent last: a page asks for a few distinct lists, and one entry let two alternating
#: lists recompress each time (1.25 s of CPU for 1.6 MB, L-general-642).
CACHE_LISTS = 8
GZIP_LEVEL = 6
_cache: "OrderedDict[tuple, list]" = OrderedDict()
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


def _bundle(names: tuple[str, ...], packed: bool = False) -> bytes:
    """The joined scripts, or their gzip (made once, only when a client asks for it)."""
    files = _app_files()
    paths = [files[name] for name in names]
    key = (names, tuple(p.stat().st_mtime_ns for p in paths))
    held = _cache.get(key)
    if held is None:
        parts = [asset_strip.strip_for_path(p.name, p.read_bytes()) for p in paths]
        #: A newline and a semicolon between files: a file ending in a line comment or
        #: an unterminated statement must not swallow the next one's first token.
        held = _cache[key] = [b"\n;\n".join(parts), None]
        while len(_cache) > CACHE_LISTS:
            _cache.popitem(last=False)
    _cache.move_to_end(key)
    if packed and held[1] is None:
        held[1] = gzip.compress(held[0], GZIP_LEVEL, mtime=0)
    return held[1] if packed else held[0]


@router.get("/bundle.js", include_in_schema=False)
def bundle(request: Request, f: str = "") -> Response:
    names = tuple(f.split(","))
    if not f or len(names) > _MAX_FILES or not all(_NAME.match(n) for n in names):
        raise HTTPException(400, "That list of files is not valid.")
    if not all(n in _app_files() for n in names):
        raise HTTPException(404, "One of those files is not part of the app.")
    headers = {"Cache-Control": "public, max-age=31536000, immutable", "Vary": "Accept-Encoding"}
    packed = "gzip" in request.headers.get("accept-encoding", "")
    body = _bundle(names, packed)
    if packed:
        headers["Content-Encoding"] = "gzip"
    return Response(body, media_type="application/javascript", headers=headers)
