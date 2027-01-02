"""Build the FastAPI app: API routers + the static frontend.

No CORS middleware: the frontend is served from the same origin as the
API, so none is needed (plan §4). Note that an absent CORS policy is not
the same as a closed door, CORS governs whether a script may *read* a
reply, not whether the request is sent or acted on. What actually refuses
a request made by another site's page is the Origin check in
core/security.py, which runs alongside the CSP from the same module.
"""

from __future__ import annotations

import functools
import gzip
import hashlib
import hmac
import importlib
import logging
import os
import re
import sys
import threading
from contextlib import asynccontextmanager, nullcontext
from pathlib import Path
from typing import Callable, NamedTuple
from urllib.parse import parse_qs

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import FileResponse
from starlette.routing import BaseRoute, Match, NoMatchFound, get_route_path
from starlette.middleware.gzip import DEFAULT_EXCLUDED_CONTENT_TYPES, GZipMiddleware

from tessellate import __version__
from tessellate.ai import autonomous, briefing, embeddings
from tessellate.search import searxng_manager
from tessellate.api import versioning
from tessellate.api import asset_strip, locale_scope, paging, routes_auth, routes_diag, routes_update, shortcut_scope, vault_scope
from tessellate.api.routes_auth import require_unlock
from tessellate.api.this_computer import is_another_device, is_docker_host
from tessellate.core import (
    model_gate,
    afterunlock,
    clock_sight,
    desk_remark,
    concurrency,
    daily_backup,
    deadline,
    deps,
    diagring,
    egress,
    events,
    gcpace,
    jobruns,
    jobs,
    logbuffer,
    netbind,
    paths,
    passes,
    security,
    startup_status,
    stream_steps,
    wal_flush,
)
from tessellate.ai import wiring
from tessellate.core.deps import init_app_state
from tessellate.entry import manager_purge, session_hooks
from tessellate.api.app_rows import LOCKED, MEDIA, OPEN, ROUTER_ROWS, Row  # noqa: F401  (the table lives in app_rows; the tests patch it here)
from tessellate.api.app_guards import (  # noqa: F401  (re-exported: callers and tests read them here)
    RequestPulse,
    SpaceGuard,
    _register_error_handlers,
    storable_text,
)

wiring.register()

# repo-root/frontend: three levels up from src/tessellate/api/app.py in a
# source checkout. A PyInstaller build has no "three levels up": everything
# bundled lands directly under the extraction root (sys._MEIPASS in onefile
# mode, or the executable's own directory in onedir mode) with the `src/`
# layer gone, so the same parents[3] math would resolve to the extraction
# root's own *parent*: a directory this app has no business reading, let
# alone one that happens to contain a "frontend" folder. Checked first and
# explicitly, not inferred from a path that only looks the same in both
# cases by coincidence.
#: The speller's app vocabulary is registered by the help topics, which routes_help
#: used to bring in at import; with routes loaded lazily (L-world-class-230) the app
#: loads them itself, about 5 ms, so the first question reads the app's own words.
importlib.import_module("tessellate.ai.help_topics_core")

session_hooks.keep()

BUNDLE_ROOT = paths.bundle_root()
FRONTEND_DIR = BUNDLE_ROOT / "frontend"


#: **Every type the page is served with, named here rather than read from the
#: machine.** Starlette asks `mimetypes`, and on Windows `mimetypes` loads the
#: registry *over* Python's own table, so a machine where an editor or an old
#: installer once set `.js` to `text/plain` (a known Windows state, and the
#: reason Django and Flask users meet a blank page there) serves `app.js` as
#: text. With `X-Content-Type-Options: nosniff` on every response
#: (`core/security.py`) the window then refuses every script, and the grammar
#: worker, a module worker, refuses a non-JavaScript type even without it.
#: The packaged Windows app is the build that meets this; the pins cost
#: nothing anywhere else.
STATIC_MIME_TYPES = {
    ".js": "text/javascript",
    ".mjs": "text/javascript",
    ".css": "text/css",
    ".html": "text/html",
    ".json": "application/json",
    ".webmanifest": "application/manifest+json",
    ".wasm": "application/wasm",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/vnd.microsoft.icon",
    ".woff2": "font/woff2",
    ".woff": "font/woff",
    ".ttf": "font/ttf",
    ".txt": "text/plain",
}


def pin_static_mime_types() -> None:
    """Put `STATIC_MIME_TYPES` over whatever the registry said. `add_type`
    initialises the table first when nothing has yet, so the registry read
    happens before these, never after them."""
    import mimetypes

    for suffix, media_type in STATIC_MIME_TYPES.items():
        mimetypes.add_type(media_type, suffix)


# (Embedding warm-up now lives in ai/embeddings.start_warmup, which also
# tracks running/failed state for the status pill.)


#: **Each asset URL is stamped with a hash of that file** (audit 2026-10-05,
#: FE-02). This replaced `_BOOT_TOKEN`, one value per server process spliced
#: onto every stamp: it fixed a real report (the desktop window's own cache
#: running yesterday's scripts for days, "basically all my bugs are still
#: there", CLAUDE.md section 5) by making every launch a *different* URL for
#: every file, which also made every launch a cold load: 0 of 49 assets
#: from cache, 2.1 MB fetched and every script parsed cold, measured after a
#: restart. A hash of the file's bytes answers the same question exactly
#: ("is this the file the browser last cached?"): an edited file gets a new
#: URL on the very next page load, with or without a restart, and an
#: unchanged one keeps its URL, so its HTTP cache and V8's code cache, across
#: launches. `STRIP_VERSION` goes into the hash too, because what is served
#: is the stripped file (`asset_strip.py`), and a changed stripper changes it.
#:
#: Keyed on (mtime, size) so a page load stats each file rather than reading
#: it; the read and hash happen once per file version.
_asset_hashes: dict[str, tuple[int, int, str]] = {}


def asset_hash(path: Path) -> str | None:
    """Ten hex characters of sha256 over a frontend file and the stripper's
    version, or None when there is no such file."""
    try:
        stat = path.stat()
    except OSError:
        return None
    if not path.is_file():
        return None
    key = str(path)
    cached = _asset_hashes.get(key)
    if cached and cached[0] == stat.st_mtime_ns and cached[1] == stat.st_size:
        return cached[2]
    digest = hashlib.sha256(path.read_bytes())
    digest.update(asset_strip.STRIP_VERSION.encode())
    value = digest.hexdigest()[:10]
    _asset_hashes[key] = (stat.st_mtime_ns, stat.st_size, value)
    return value


#: A local URL carrying the version stamp, in the page's markup.
_STAMPED_URL = re.compile(rb"(/[A-Za-z0-9_./-]+)\?v=" + re.escape(__version__.encode()) + rb"(?![\w.-])")


def _stamp_for(rel: str) -> str:
    digest = asset_hash(FRONTEND_DIR / rel.lstrip("/"))
    return f"{__version__}-{digest}" if digest else __version__


def asset_stamps() -> dict[str, str]:
    """Every script and stylesheet a page can load after boot, mapped to its
    stamp: what `lazyAssetStamp` (frontend/js/app.js) reads for a lazy bundle
    or a worker, so a file loaded on demand is stamped by its own bytes too.

    **Stylesheets as well as scripts.** A lazy bundle's own stylesheet
    (`/css/library-lazy.css` in `LAZY_MODULES`) was not in the map, so it
    took app.js's stamp, and a stamped URL is cached `immutable` for a year:
    an edited library-lazy.css with app.js unchanged was the same URL, and
    the desktop window, whose cache outlives every launch, kept the old
    rules (the trap in CLAUDE.md section 5)."""
    stamps = {
        f"/js/{p.name}": _stamp_for(f"/js/{p.name}")
        for p in sorted((FRONTEND_DIR / "js").glob("*.js"))
    }
    stamps.update(
        (f"/css/{p.name}", _stamp_for(f"/css/{p.name}"))
        for p in sorted((FRONTEND_DIR / "css").glob("*.css"))
    )
    return stamps


#: The pages of their own whose local stamps are rewritten as they are
#: served. `clip.html` and `capture.html` joined (OPEN 1101): a plain
#: `?v=<version>` let an edit inside one version be served stale from the
#: immutable HTTP cache.
STAMPED_PAGES = ("offline.html", "clip.html", "capture.html", "desktop-companion.html")


def served_offline_html(name: str = "offline.html") -> bytes:
    """`offline.html` as served: the page the service worker shows when the
    server cannot be reached (frontend/sw.js), with its local stamps given
    each file's hash exactly as `index.html`'s are, so the stylesheets it
    links are the same URLs (and the same cache entries) the app loaded.
    The same for the other `STAMPED_PAGES`."""
    page = FRONTEND_DIR / name
    stripped = asset_strip.strip_for_path(name, page.read_bytes())
    return _STAMPED_URL.sub(
        lambda m: m.group(1) + b"?v=" + _stamp_for(m.group(1).decode()).encode(), stripped
    )


_index_cache: dict[str, object] = {}


def served_index_html() -> bytes:
    """`index.html` as served: comments stripped, every local `?v=<version>`
    given its file's own hash, and the lazy scripts' stamps carried in a
    `<meta name="asset-stamps" content="/js/a.js=<stamp>,...">` (a meta, not
    a JSON `<script>`: the page holds no inline script at all,
    `test_static_freshness.py`). Rebuilt only when the page or a stamp
    moves."""
    page = FRONTEND_DIR / "index.html"
    stat = page.stat()
    stamps = asset_stamps()
    source = (stat.st_mtime_ns, stat.st_size)
    if _index_cache.get("source") != source:
        stripped = asset_strip.strip_for_path("index.html", page.read_bytes())
        _index_cache["source"] = source
        _index_cache["stripped"] = stripped
        _index_cache["urls"] = sorted({m.group(1) for m in _STAMPED_URL.finditer(stripped)})
    # Every stamped URL's stamp is part of the key: an edited stylesheet
    # changes the page as surely as an edited page does.
    referenced = tuple(_stamp_for(url.decode()) for url in _index_cache["urls"])  # type: ignore[union-attr]
    signature = (source, referenced, tuple(stamps.values()))
    if _index_cache.get("signature") == signature:
        return _index_cache["body"]  # type: ignore[return-value]
    body = _index_cache["stripped"]
    body = _STAMPED_URL.sub(
        lambda m: m.group(1) + b"?v=" + _stamp_for(m.group(1).decode()).encode(), body
    )
    data = ",".join(f"{path}={stamp}" for path, stamp in stamps.items()).encode()
    block = b'<meta name="asset-stamps" content="' + data + b'">'
    head_end = body.lower().find(b"</head>")
    body = body[:head_end] + block + body[head_end:] if head_end != -1 else body + block
    _index_cache["signature"] = signature
    _index_cache["body"] = body
    return body


class _UnversionedStatic(StaticFiles):
    """A static folder that is not part of the API, so not under `/api/v1`."""

    async def get_response(self, path: str, scope):
        if versioning.is_versioned(scope):
            raise StarletteHTTPException(status_code=404)
        return await super().get_response(path, scope)


def _tags_of(scope) -> set[str]:  # noqa: ANN001
    """The entity tags a request's `If-None-Match` lists (weak marks dropped)."""
    raw = Headers(scope=scope).get("if-none-match", "")
    return {part.strip().removeprefix("W/") for part in raw.split(",") if part.strip()}


class RevalidatedStatic(StaticFiles):
    """The frontend, served so a cache can never hand back yesterday's build.

    **This is a desktop-app bug hiding in a header.** `StaticFiles` sends
    `last-modified` and an `etag` but no `Cache-Control` at all, and a response
    with neither `Cache-Control` nor `Expires` is one an HTTP cache may reuse
    *without asking*: for a heuristic fraction of its age (RFC 9111 §4.2.2).
    In a browser you press reload and never notice. The desktop shell has no
    reload, is a WebView2/WebKit instance with its own on-disk cache, and
    restarts the *process* without invalidating anything, so after an update
    the app can go on running the previous `app.js` indefinitely.

    That is precisely the shape of "the recycle bin's Empty now button is still
    broken": the fix for it (§35F's in-app confirm dialog) is in the file, and
    the flow was driven end to end in Chromium against this server, the dialog
    opens, the notes go, the server reports an empty bin. A user still seeing
    the old behaviour is running the old script.

    `no-cache` is not `no-store`: the file is still cached, and the conditional
    request still answers 304 from the etag above. All it removes is the
    guessing. Everything here is served from localhost, so the cost of a
    revalidation round-trip is not a real cost.

    **The `?v=<version>` stamp changes this calculus for exactly the URLs
    that carry it** (INBOX 47). `test_asset_cache_busting.py` already
    guarantees every local css/js reference in `index.html` is stamped with
    the current `__version__`, and a stamped URL is a *different* URL on
    every release: nothing is ever served stale from it, unlike the
    unstamped path above where staleness is only *revalidated* away. So a
    stamped request gets `public, max-age=31536000, immutable` (the
    one-year-plus-immutable idiom browsers treat as "never revalidate")
    instead of `no-cache`, saving the round trip `no-cache` still pays.
    Unstamped requests (`/vendor/*`, deliberately unstamped per that same
    test, and any bare path) keep the `no-cache` behaviour above unchanged.

    **`index.html` itself is rewritten as it is served** (`served_index_html`):
    every `?v={__version__}` becomes `?v={__version__}-<hash of that file>`,
    so a file edited between two launches is a new URL the moment the page
    is next loaded (the desktop window's own cache, which the old per-launch
    `_BOOT_TOKEN` was there for, can never run yesterday's file), while an
    unchanged file keeps its URL and its cache across launches (audit
    2026-10-05, FE-02: the token had made every launch a cold load).
    """

    #: `index.html`'s body needs to change whenever any asset does (it is the
    #: source of every other URL's `?v=` stamp), *even when the file on disk
    #: has not*: an edited `app.js` changes the page's stamp for it. Handled
    #: before `super()` is ever called, not after: `StaticFiles.get_response` answers a conditional
    #: `If-None-Match`/`If-Modified-Since` against the file's own constant
    #: etag/mtime with a 304 before this class sees a status code to check,
    #: and a 304 tells the browser to keep exactly the stale cached body
    #: this fix exists to stop it keeping. Skipping `super()` for this one
    #: path means no validator is ever computed or sent, no conditional
    #: request has grounds to fire, and every request gets this boot's real
    #: body. Three spellings of the same request reach here: Starlette's own
    #: `get_path` runs `os.path.normpath` on the route, which turns `/`'s
    #: empty split into `"."` rather than `""` (confirmed live: the first
    #: version of this checked `""` and never fired), and a request for the
    #: file by its literal name arrives as `"index.html"` unchanged.
    _INDEX_PATHS = ("", ".", "index.html")

    async def get_response(self, path: str, scope):
        #: `/api/v1` is the API and nothing else (H4, `api/versioning.py`).
        if versioning.is_versioned(scope):
            raise StarletteHTTPException(status_code=404)
        #: `super().get_response` raises this same 405 for anything but
        #: GET/HEAD; the bypass above skips straight past that check along
        #: with the conditional-request one, so it has to raise it itself.
        if path in self._INDEX_PATHS and scope["method"] not in ("GET", "HEAD"):
            raise StarletteHTTPException(status_code=405)
        if path in self._INDEX_PATHS:
            body = await run_in_threadpool(served_index_html)
            #: INBOX 867: a page reached over the network says so, and the
            #: lock card shows "Install the certificate" by CSS alone.
            if not netbind.arrived_on_loopback(scope.get("server")):
                body = body.replace(b"<html ", b'<html data-lan="1" ', 1)
            #: A validator of the page as served (L-general-674): a hash of this very body, so the stamps and the
            #: LAN marker are in it and an edited asset can never be confirmed stale. The bypass above stays: the
            #: tag is computed here from the real body, never from the file's own constant etag.
            tag = '"' + hashlib.sha256(body).hexdigest()[:32] + '"'
            headers = {"Cache-Control": "no-cache", "ETag": tag}
            if tag in _tags_of(scope):
                return Response(status_code=304, headers=headers)
            return HTMLResponse(content=body, headers=headers)
        if path in STAMPED_PAGES and scope["method"] in ("GET", "HEAD"):
            response = HTMLResponse(content=await run_in_threadpool(served_offline_html, path))
            response.headers["Cache-Control"] = "no-cache"
            return response
        strip = self._strippable(path)
        if strip and "range" in Headers(scope=scope):
            # A stripped file is one representation, served whole: a byte
            # range of it would be a range of something no validator names.
            scope = {
                **scope,
                "headers": [(k, v) for k, v in scope.get("headers", []) if k.lower() != b"range"],
            }
        response = await self._found(path, scope)
        response = await self._precompressed(response, scope, strip)
        query = scope.get("query_string", b"")
        if isinstance(query, bytes):
            query = query.decode("latin-1")
        stamped = "v" in parse_qs(query)
        if stamped:
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        else:
            response.headers.setdefault("Cache-Control", "no-cache")
        return response

    async def _found(self, path: str, scope):
        response = self._at_hand(path, scope)
        if response is None:
            response = await super().get_response(path, scope)
            if isinstance(response, FileResponse):
                self._where[path] = str(response.path)
        return response

    @functools.cached_property
    def _where(self) -> dict[str, str]:
        """The file each path was answered with, so one that is not in memory is not looked up twice."""
        return {}

    def _at_hand(self, path: str, scope):
        """The answer for a file whose compressed bytes are in memory: looked up here, not on a worker thread, since each
        hand-over waits for the interpreter behind whatever else is running (`core/gcpace.py`). None for any other."""
        if scope["method"] not in ("GET", "HEAD") or self._where.get(path) not in self._gzip_cache:
            return None
        try:
            full, stat = self.lookup_path(path)
        except (OSError, ValueError):  # Starlette's own look says which refusal it is
            return None
        if stat is None or self._gzip_cache.get(str(full), (0, 0))[:2] != (stat.st_mtime_ns, stat.st_size):
            return None
        return self.file_response(full, stat, scope)

    #: **Each file is compressed once, not on every fetch** (INBOX 472).
    #: `GZipMiddleware` compressed a static file afresh on every request:
    #: measured on loopback, `08-consistency.css` (448 KB) took 22 to 46 ms
    #: gzipped against 5 ms sent as it is, `app.js` 10 ms against 4, and a
    #: launch used to fetch every stylesheet and script again (a per-process
    #: stamp gave each one a new URL). So every start paid the whole frontend's
    #: compression on the server's one event loop while the boot's own API
    #: calls queued behind it. The bytes are kept per file, keyed on its
    #: mtime and size, so an edited file is compressed again on its next
    #: fetch and an unchanged one never is. The response carries
    #: `Content-Encoding`, which `GZipMiddleware` reads as "already done" and
    #: passes through. Level 9 rather than the middleware's 6: paid once per
    #: file version instead of per request, it is worth the 0.2 to 0.6% it
    #: takes off the wire (`app.js` 42,997 to 42,922 bytes).
    #:
    #: Kept on disk as well (`<data dir>/cache/static-gz`), because a launch
    #: is a new process: an in-memory copy alone is cold on exactly the start
    #: it was meant for. The whole frontend is 448 ms of compression on the
    #: sandbox, about 150 of it on the boot path, paid once per file version
    #: rather than once per launch. Backups copy the database only, so the
    #: folder is never in one, and anything going wrong with it (a read-only
    #: data dir, a full disk) falls back to compressing in memory.
    #: `application/wasm` (audit 2026-10-05, FE-03): the grammar checker's
    #: 15.9 MB binary is 8 MB gzipped. It was left out because the middleware
    #: compressed it on every fetch (755 ms); here that is paid once per
    #: version and read from `<data dir>/cache/static-gz` after.
    _GZIP_TYPES = (
        "text/",
        "application/javascript",
        "application/json",
        "image/svg+xml",
        "application/wasm",
    )
    _gzip_cache: dict[str, tuple[int, int, bytes]] = {}

    #: **Comments are stripped from what is served** (audit 2026-10-05, FE-01):
    #: the app's own `js/*.js`, `css/*.css` and `surfaces/*.html` (and `index.html`, above), never
    #: `vendor/`, never the files on disk. See `asset_strip.py` for why and how.
    @staticmethod
    def _strippable(path: str) -> bool:
        path = path.replace("\\", "/")
        return (
            (path.startswith("js/") and path.endswith(".js"))
            or (path.startswith("css/") and path.endswith(".css"))
            or (path.startswith("surfaces/") and path.endswith(".html"))
        )

    def _gzip_candidate(self, response, scope, strip: bool):
        """(stat, wants_gzip) when this response should be re-served from the gzip cache, else None."""
        if not isinstance(response, FileResponse) or response.status_code != 200:
            return None
        if scope["method"] not in ("GET", "HEAD"):
            return None
        request_headers = Headers(scope=scope)
        wants_gzip = "gzip" in request_headers.get("accept-encoding", "")
        if not strip and (scope["method"] != "GET" or not wants_gzip or "range" in request_headers):
            return None
        media_type = (response.media_type or "").lower()
        if not strip and not media_type.startswith(self._GZIP_TYPES):
            return None
        stat = response.stat_result
        if stat is None or (not strip and stat.st_size < 500):
            return None
        return stat, wants_gzip

    async def _precompressed(self, response, scope, strip: bool = False):
        candidate = self._gzip_candidate(response, scope, strip)
        if candidate is None:
            return response
        stat, wants_gzip = candidate
        key = str(response.path)
        cached = self._gzip_cache.get(key)
        if cached and cached[0] == stat.st_mtime_ns and cached[1] == stat.st_size:
            body = cached[2]
        else:
            body = await run_in_threadpool(_static_gzip, key, stat.st_mtime_ns, stat.st_size, strip)
            self._gzip_cache[key] = (stat.st_mtime_ns, stat.st_size, body)
        headers = {
            k: v
            for k, v in response.headers.items()
            if k.lower() not in ("content-length", "content-encoding")
        }
        headers["Vary"] = "Accept-Encoding"
        if wants_gzip:
            headers["Content-Encoding"] = "gzip"
        else:
            body = gzip.decompress(body)
        if scope["method"] == "HEAD":
            headers["Content-Length"] = str(len(body))
            return Response(content=b"", headers=headers, media_type=response.media_type)
        return Response(content=body, headers=headers, media_type=response.media_type)


def _static_gzip(path: str, mtime_ns: int, size: int, strip: bool = False) -> bytes:
    """A static file's gzip bytes, from the disk cache or compressed now.

    One file per path, named for its version, so an edited file's old copy is
    replaced rather than accumulated (RevalidatedStatic._precompressed). A
    stripped file's name carries the stripper's version as well, so a new
    stripper never reads an old one's output."""
    stem = hashlib.sha1(path.encode(), usedforsecurity=False).hexdigest()[:16]
    if strip:
        size = f"{size}-s{asset_strip.STRIP_VERSION}"  # type: ignore[assignment]
    try:
        folder = deps.get_config().data_dir / "cache" / "static-gz"
    except Exception:  # noqa: BLE001  # no data dir yet is no reason to fail a page
        folder = None
    if folder is not None:
        try:
            return (folder / f"{stem}-{mtime_ns}-{size}.gz").read_bytes()
        except OSError:
            # Not cached yet (or unreadable): it is compressed below instead.
            pass
    raw = Path(path).read_bytes()
    if strip:
        raw = asset_strip.strip_for_path(path, raw)
    # Level 9 for the app's own text (paid once per version); 6 for a large
    # binary such as the grammar checker's 15.9 MB WASM, where 9 takes
    # seconds longer for well under a percent.
    body = gzip.compress(raw, 9 if len(raw) < 4_000_000 else 6, mtime=0)
    if folder is not None:
        try:
            folder.mkdir(parents=True, exist_ok=True)
            for stale in folder.glob(f"{stem}-*.gz"):
                stale.unlink(missing_ok=True)
            partial = folder / f"{stem}.{os.getpid()}.part"
            partial.write_bytes(body)
            os.replace(partial, folder / f"{stem}-{mtime_ns}-{size}.gz")
        except OSError:
            # A read-only or full data dir only costs the next launch a compression.
            pass
    return body


def warm_static(rest: Callable[[], None] | None = None) -> None:
    """Strip and compress every script and stylesheet once, behind the lock screen (PR 333).

    A file was stripped and gzipped on its first fetch, so the first board after an update or on a
    new data dir paid that for 191 files at once (1.3 s cold against 0.47 s warm here; 6 to 10 s on
    a CI runner). Same cache, same key as `RevalidatedStatic._precompressed` (Starlette's realpath)."""
    cache = RevalidatedStatic._gzip_cache
    for path in sorted([*FRONTEND_DIR.glob("js/*.js"), *FRONTEND_DIR.glob("css/*.css")]):
        key = os.path.realpath(path)
        stat = os.stat(key)
        held = cache.get(key)
        if not (held and held[:2] == (stat.st_mtime_ns, stat.st_size)):
            if rest is not None:
                rest()
            cache[key] = (stat.st_mtime_ns, stat.st_size, _static_gzip(key, stat.st_mtime_ns, stat.st_size, True))


def clear_static_cache() -> int:
    """Drop the compressed static files, in memory and on disk (INBOX 487).

    Only `<data dir>/cache/static-gz`'s own `.gz` and `.part` files: the
    notebook is not in there, and the next fetch compresses again. Returns how
    many files went."""
    RevalidatedStatic._gzip_cache.clear()
    removed = 0
    try:
        folder = deps.get_config().data_dir / "cache" / "static-gz"
        for path in [*folder.glob("*.gz"), *folder.glob("*.part")]:
            path.unlink(missing_ok=True)
            removed += 1
    except OSError:
        # A folder that cannot be listed or a file in use is a cache that
        # stays; the memory copy is already gone.
        pass
    return removed


def _purge_expired_bin_entries() -> None:
    """Recycle-bin auto-clear: permanently drop entries
    binned longer than the user's configured number of days."""
    try:
        session = deps.get_db().session()
        try:
            config = deps.get_config()
            days = int(config.get_preference("recycle_bin_days", 30))
            if not clock_sight.believable(session):
                return
            with events.acting_as("system:recycle-bin"):
                manager_purge.purge_expired_deleted(session, days, uploads_dir=config.uploads_dir)
                # The bin's documents and reminders, on the same rule.
                from tessellate.core import file_bin
                from tessellate.entry import bin as other_bin
                from tessellate.entry import kept_bin

                other_bin.purge_expired(session, days)
                kept_bin.purge_expired(session, days)
                file_bin.purge_expired(session, config.data_dir, days)
            manager_purge.clear_dangling_filing_similar(session)
        finally:
            session.close()
    except Exception:  # noqa: BLE001  # a failed purge must never block startup
        # Swallowing the failure is right; swallowing the reason is not. A bin
        # that has quietly stopped clearing is invisible until the disk fills.
        logging.getLogger("tessellate.startup").warning(
            "the recycle-bin auto-clear didn't run this start", exc_info=True
        )


def _compact_event_log() -> None:
    """Keep `audit_log` from growing by a copy of every note on every edit.

    Beside the recycle-bin clear above and for the same reason: it is work
    that has to happen on a schedule in an app with no scheduler, so it
    happens once per launch, cheaply, and never stops the app from starting.

    Compaction, not deletion: `events.compact`'s own docstring says why
    (an entity's events have to keep replaying to its current state), and
    what it gives up (a version older than the window is no longer readable).
    The window is a preference so a notebook that wants a longer memory can
    have one without a code change.
    """
    try:
        session = deps.get_db().session()
        try:
            config = deps.get_config()
            days = int(
                config.get_preference("event_log_days", events.COMPACT_AFTER_DAYS)
            )
            if not clock_sight.believable(session):
                return
            summary = events.compact(session, older_than_days=days)
            if summary["events"]:
                # Worth a line: this is the one background job that makes a
                # note's older history stop being readable, so a person
                # looking for why should find it said plainly.
                logging.getLogger("tessellate.startup").info(
                    "event log compacted: %s events across %s items now keep "
                    "their record but not their text",
                    summary["events"],
                    summary["entities"],
                )
        finally:
            session.close()
    except Exception:  # noqa: BLE001  # a failed compaction must never block startup
        logging.getLogger("tessellate.startup").warning(
            "the event log compaction didn't run this start", exc_info=True
        )


#: Housekeeping's two steps, by name, for `core/passes.py` (Run now in
#: Background tasks). Looked up on this module at call time, so a test that
#: stands in for one is honoured here as in `_startup_maintenance`.
def _purge_step() -> None:
    _purge_expired_bin_entries()


def _compact_step() -> None:
    _compact_event_log()


passes.register_housekeeping("purge-bin", _purge_step)
passes.register_housekeeping("compact-history", _compact_step)


def _desk_remarks(session, now) -> list:  # noqa: ANN001
    """The desk companion's remarks are the dashboard's (`remarks_warm`), brought in when it first asks."""
    from tessellate.api import remarks_warm

    return remarks_warm.found_for(session, now)


desk_remark.register_remarks(_desk_remarks)


#: A function, not an alias, so the start-up table's name resolves to a def here
#: and `passes` can be stood in for in a test (as with the two steps above).
def _clear_dangling_similar() -> None:
    passes._clear_dangling_similar()


def _install_pending_extras() -> None:
    """The optional packages ticked in Setup (installer.iss writes their ids
    to pending-extras.txt), installed now as one background job with its
    progress and Stop, instead of freezing Setup's window for minutes."""
    from pathlib import Path

    from tessellate.core import extras

    pending = Path(deps.get_config().data_dir) / "pending-extras.txt"
    if not pending.is_file():
        return
    ids = [part.strip() for part in pending.read_text(encoding="utf-8", errors="replace").split(",") if part.strip()]
    #: A retired id (python-docx, `docx`, went in Brief 42) from a Setup older
    #: than this app would otherwise fail the whole list with "No such extra".
    ids = [extra_id for extra_id in ids if extra_id in extras.EXTRAS_BY_ID]
    if not ids:
        pending.unlink(missing_ok=True)
        return
    started, message = extras.start_bulk("install", ids)
    logging.getLogger("tessellate.startup").info("packages picked in Setup %s: %s", ids, message)
    #: Only once the job is running: another install in hand at launch refuses
    #: the list, and a list deleted before it was accepted was a pick lost
    #: (Brief 101c). The next launch asks again; a package already there is
    #: skipped, and a Stop on the job is the person's answer for this run.
    if started:
        pending.unlink(missing_ok=True)


def _choose_chat_model_if_missing() -> None:
    """The stored chat model is not installed (a fresh install's llama3.2):
    use the best one that is, and log it. Ollama not running: nothing to do."""
    from tessellate.ai import model_manager as mm

    config, ollama = deps.get_config(), deps.get_ollama()
    if ollama is None or not ollama.is_running():
        return
    mm.choose_chat_model_if_missing(config, ollama.list_models())


def _startup_maintenance() -> None:
    """The once-per-launch housekeeping, off the path to the first byte
    (ARCH-19). Looked up on the module at call time, so a test can stand in
    for each. Each step already logs and swallows its own failure."""
    module = sys.modules[__name__]
    #: Recorded as "Housekeeping" (INBOX 713), so Background jobs can say
    #: when it last ran beside its Run now (`core/passes.py`).
    with jobruns.started_by("start-up"), jobruns.job_run("maintenance") as run:
        steps = (
            #: First: each step can wait `LONGEST_HOLD` for a calm moment in an app in use, so
            #: a pick started in its turn began minutes late. It only starts a background job.
            ("_install_pending_extras", "Install the packages picked in Setup"),
            ("_check_notebook_file", "Check the notebook file"),
            ("_check_data_folder", "Check the data folder"),
            ("_sweep_sealed_leftovers", "Clear temporary copies of private files"),
            ("_mend_category_names", "Mend category names saved with a broken bar"),
            ("_keep_older_notebook", "Look for notes an older version wrote"),
            #: Before the bin is purged: a clock that jumped ahead makes the whole
            #: bin look expired, and this copy is then the way back to it.
            ("_backup_if_due", "Back up if today's is due"),
            ("_purge_expired_bin_entries", "Clear expired notes from the bin"),
            ("_compact_event_log", "Tidy the edit history"),
            ("_clear_dangling_filing_pointers", "Clear stale duplicate warnings"),
            ("_clear_dangling_similar", "Clear near-duplicate marks to deleted notes"),
            ("_rewrite_old_pages", "Clear old copies of text from the database file"),
            ("_choose_chat_model_if_missing", "Choose a chat model you have"),
            ("_read_note_dates", "Queue reading the dates written in your notes"),
            ("_seed_companion_milestone", "Note how many notes there are"),
            #: These three last: their length is the notebook's, and Stop ends any between two notes.
            ("_join_waiting_links", "Join links written before their notes"),
            ("_read_notes_for_filing", "Read your notes for filing"),
            ("_join_contacts_to_notes", "Join contacts to the notes that name them"),
        )
        run.plan([words for _, words in steps])
        for index, (step, words) in enumerate(steps):
            run.say(f"{words}.")
            try:
                #: The Setup pick takes no turn: it only starts a job of its own, and waiting for a calm
                #: moment while the app is in use had it late or never (L-general-11804).
                with nullcontext() if step == "_install_pending_extras" else afterunlock.turn():
                    getattr(module, step)()
            except Exception:  # noqa: BLE001  # one step must not stop the next
                logging.getLogger("tessellate.startup").warning("startup maintenance step %s failed", step, exc_info=True)
                run.say(f"That step did not finish: {words.lower()}. Settings, Logs has the detail.")
            run.step(index + 1)
        run.result = "at start"


def _maintenance_stopped() -> bool:
    from tessellate.core import jobs, passes

    return jobs.stop_requested() or passes.stop_requested("maintenance")


def _read_notes_for_filing() -> None:
    """So the first note saved is not the one that waits for it (`ai/lexical_filing.warm`)."""
    from tessellate.ai import lexical_filing

    with deps.get_db().session() as session:
        lexical_filing.warm(session, _maintenance_stopped)


def _join_waiting_links() -> None:
    """Links an older version left off the graph, once (`entry/relink.py`)."""
    from tessellate.entry import relink

    relink.run(_maintenance_stopped)


def _join_contacts_to_notes() -> None:
    """Contacts from before they were matched to notes, and any match a job was stopped in (`core/passes.py`)."""
    from tessellate.core import passes

    passes.join_contacts_to_notes(_maintenance_stopped)


def _rewrite_old_pages() -> None:
    """A notebook from an earlier version, rewritten once (`backup_tidy.rewrite_old_pages`)."""
    from tessellate.ai import adapt_capture
    from tessellate.core import backup_tidy
    from tessellate.entry import private_files, private_tags

    engine = deps.get_db().engine
    if backup_tidy.scrub_owed(engine):  # the app was stopped, or the disk was full, before it was done
        with deps.get_db().session() as session:
            private_files.scrub_private_leftovers(session)
    if not backup_tidy.rewrite_due(engine):
        backup_tidy.clear_copies(engine)
        return
    #: Once, before the rewrite marks the file: an earlier version kept a private note's tags in the capture defaults.
    with deps.get_db().session() as session:
        private_tags.forget_unshared(session, adapt_capture.stored_tags(deps.get_config().data_dir))
    backup_tidy.rewrite_old_pages(engine)


def _mend_category_names() -> None:
    """Category names saved with a broken bar for "&" are renamed once (L803)."""
    from tessellate.entry.manager_categories import mend_broken_bar_names

    session = deps.get_db().session()
    try:
        mend_broken_bar_names(session)
    finally:
        session.close()


def _clear_dangling_filing_pointers() -> None:
    """Drop `filing_similar_id` values whose note is gone (`entry/filing_sweep.py`)."""
    from tessellate.entry import filing_sweep

    session = deps.get_db().session()
    try:
        filing_sweep.clear_dangling(session)
    finally:
        session.close()


def _read_note_dates() -> None:
    """Notes saved before written-out dates were read get them read once, as
    a background job that resumes where it stopped (`entry/redate.py`)."""
    from tessellate.entry import redate

    redate.enqueue_if_pending()


def _seed_companion_milestone() -> None:
    """The notes already here are the desk companion's baseline, so a restart at 100 notes does not cheer the 100 again
    (`core/companion_events.seed`)."""
    from tessellate.entry.capture import note_total
    from tessellate.core import companion_events

    session = deps.get_db().session()
    try:
        companion_events.seed(note_total(session))
    finally:
        session.close()


def _check_notebook_file() -> None:
    """SQLite's quick check on the notebook, first, before anything writes
    (WORLD_CLASS 25e). The page shows the notice from `/backups/integrity`;
    a damaged file is never copied over a good backup, because the daily
    backup checks its own copy (`backup.verify_copy`) and refuses it."""
    deps.check_notebook_file()


def _sweep_sealed_leftovers() -> None:
    """Plain temp copies of a private space's files and half-written
    rewrites a crash left behind (L-world-class-52, `core/sealed_files.py`)."""
    from tessellate.core import sealed_files, selfcheck

    cfg = deps.get_config()
    sealed_files.sweep_leftovers(cfg.data_dir, (cfg.uploads_dir,))
    selfcheck.sweep_scratch(cfg.data_dir)


def _check_data_folder() -> None:
    """The folders the app owns made again, and the attached files the disk
    lacks counted (INBOX 1573, `core/selfcheck.py`); Settings, About, Health
    shows the report. Before the backup, so a missing backups folder is made
    again and today's copy lands in it."""
    from tessellate.core import selfcheck

    session = deps.get_db().session()
    try:
        selfcheck.run(deps.get_config(), session)
    finally:
        session.close()


def _keep_spare_room() -> None:
    """Notes still save on a full disk (`core/spare_room.py`)."""
    from tessellate.core import spare_room

    spare_room.hold(deps.get_config().data_dir)


def _keep_older_notebook() -> None:
    """`memorymap.db` written again after the rename (`core/older_notebook.py`)."""
    from tessellate.core import older_notebook

    older_notebook.keep(deps.get_config().data_dir)


def _backup_if_due() -> None:
    """Today's local backup, at the start (`core/daily_backup.py`)."""
    daily_backup.run_if_due("Today's backup was due when the app started.", "at start")


def _start_searxng_if_asked() -> None:
    """Bring the user's own search engine up with the app, when they asked.

    Reported: *"maybe a setting for allowing the searxng or web search to be on
    or automatically started which is togglable? it keeps disabling itself."*
    Web search was not disabling itself, the *engine* was gone. SearXNG runs
    as a container this app starts on demand, and nothing restarted it after a
    reboot or a `docker` restart, so every search after that fell back to
    DuckDuckGo, which rate-limits and answers with an error. From the outside
    those are indistinguishable from the setting having switched itself off.

    Off by default, because starting a container is not something a local-first
    app should do to a machine without being asked. In a thread, because the
    start can take tens of seconds pulling an image and a slow engine must not
    be a slow app, and inside a try, for the reason the two functions above
    give: a failure here must never stop Tessellate from opening.
    """
    try:
        config = deps.get_config()
        if not config.get_preference("searxng_autostart", False):
            return
        jobs.thread("searxng-autostart", lambda: searxng_manager.start(config.data_dir))
    except Exception:  # noqa: BLE001  # a failed autostart must never block startup
        logging.getLogger("tessellate.startup").warning(
            "SearXNG autostart didn't run this start", exc_info=True
        )


#: The path segments the first screen asks for (`frontend/js/page-ahead.js`'s replay and the dashboard's reads),
#: so their routers are the ones built while the lock screen is up, before the rest of the table.
FIRST_SCREEN = (
    "/preferences /entries /categories /backups /models /tasks /reminders /adapt /insights /statistics "
    "/goals /most-opened /graph /chat /spaces /update /privacy /power /ask-history /auth /kept-words "
    "/contacts /read /tidy /conversations /desktop"
)


def _warm_routes(app) -> None:
    """Pay FastAPI's one-time route build at launch, not on the first request (INBOX 1591).

    The first dispatch of any request builds the effective routes of every
    router under one lock: about 0.9 s here for ~240 paths, so the browser's
    boot burst (`/models/status` among them) all waited on it, 3.9 s on the
    owner's machine. One in-process `/health` takes that cost while the lock
    screen is still up. On the pool's thread Jobs, not the event loop; a
    failure only means the first real request pays as before. Skipped under
    pytest, where every test app would pay a second for nothing.

    **It gives way to a request** (L-general-5706): importing the routers takes
    seconds of the interpreter, and run beside the first burst it was what the
    burst waited behind. It stops between modules while the app is `stirring`,
    and what the page needs meanwhile the request imports for itself.
    """
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return

    def warm() -> None:
        import asyncio

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(_message) -> None:
            return None

        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": "/health",
            "raw_path": b"/health",
            "query_string": b"",
            "root_path": "",
            "headers": [(b"host", b"127.0.0.1")],
            "client": ("127.0.0.1", 0),
            "server": ("127.0.0.1", 80),
        }
        try:
            # A lazy app (L-world-class-230) includes the rest of its routers here,
            # behind the lock screen, so the first requests after the unlock do not
            # import them one by one; the `/health` after them builds their routes.
            lazy = getattr(app.state, "lazy_routes", None)
            if lazy is not None:
                lazy.load_all(rest=afterunlock.hold_for_calm, first=FIRST_SCREEN)
            gcpace.settle()
            asyncio.run(app(scope, receive, send))
            warm_static(rest=afterunlock.hold_for_calm)
            _warm_code()
            gcpace.settle()
        except Exception:  # noqa: BLE001  # a warm-up that fails changes nothing but the first request's time
            logging.getLogger("tessellate.startup").debug("route warm-up did not run", exc_info=True)

    jobs.thread("route warm", warm)


def _prewarm_answers() -> None:
    """The slow answers the first page asks for (the model list, the search engine's state, the text readers),
    each found on a thread of its own. Their route modules are imported here, on the warm-up's thread: in the
    lifespan they held the port shut for a third of a second (L-general-6366)."""

    def ask() -> None:
        from tessellate.api import routes_files_ocr, routes_models, routes_websearch

        routes_models.prewarm_installed()
        routes_websearch.prewarm_status()
        routes_files_ocr.READERS_ANSWER.prewarm()

    jobs.thread("first answers", ask)


def _warm_code() -> None:
    """The one-time costs that read no note: the word lists, the spelling pairs, the recognisers' patterns and the
    topic words. The first dashboard paid them inside its own requests (about a second on the owner's PC), since
    the work that filled them waited for the unlock; only the notes themselves have to (L-general-8551)."""
    from tessellate.ai import promises_read, spelling, taxonomy, warm_reads
    from tessellate.core import power

    if not (deps.get_config().get_preference("warm_search_model_at_launch", True) and power.allowed("warmup")):
        return
    spelling.warm_in_background()
    with afterunlock.turn():
        warm_reads.warm_code()
    with afterunlock.turn():
        taxonomy.topic_hits("golf and a dentist")
    with afterunlock.turn():
        promises_read.make_ready(afterunlock.Turns().rest)


def _start_autonomous_loop() -> None:
    """Start the background librarian's scheduler (§39).

    This call is the whole feature. Without it `autonomous.py` is imported and
    never run, which is exactly how it shipped: Settings offered an interval,
    an on/off switch and three task toggles, all of them wired to preferences
    that nothing ever read. The switch inside the loop stays the authority on
    whether a pass happens, so starting the scheduler unconditionally here is
    safe: a disabled notebook just sleeps.
    """
    try:
        autonomous.reset_state()  # a new app is a new notebook: not the last one's Quit
        autonomous.start()
    except Exception:  # noqa: BLE001  # same rule as the three above
        logging.getLogger("tessellate.startup").warning(
            "the autonomous scheduler didn't start", exc_info=True
        )


#: How long shutdown waits for the background pool's workers. Short: the only
#: thing that can still be running is one job (a Tesseract pass or a model
#: call), the workers are daemons, and a quit that waits for a vision read of
#: a 20-page scan is the hang `jobs.stop_all` was written to prevent.
_JOB_SHUTDOWN_SECONDS = 3.0


def _finish_restore() -> None:
    """A restore the last process was killed in the middle of has files to put back yet (L-general-4645)."""
    from tessellate.core import backup_files, sync_state

    config = deps.get_config()
    if backup_files.finish_interrupted(Path(config.data_dir), Path(config.db_path)) is not None:
        sync_state.restored(config.data_dir)


def _start_services() -> Path:
    """`create_app`'s first step: the logs, the egress ledger, the app's
    state, interrupted jobs, the launcher's choices and the local services,
    in the order they always started. Returns the ledger's path, which the
    lifespan flushes at shutdown. Lifted with no behaviour change (audit
    2026-10-05, ARCH-22: create_app was 354 lines)."""
    pin_static_mime_types()
    logbuffer.install()  # start capturing logs for the Settings viewer
    diagring.install_query_hook()  # slow statements, for the diagnostics report
    # The privacy receipt's record (core/egress.py): before anything below
    # can open a socket, so a startup download or a warmup that phones home
    # is on the receipt too. Idempotent, and permanent by design.
    egress.install()
    # Coarse phase markers for the desktop launcher's loading window
    # (core/startup_status.py): the only reader, and a no-op for every
    # other way this app runs (the web build, tests, `python -m tessellate`
    # without `--desktop`), since nothing else ever calls get_phase().
    startup_status.set_phase(startup_status.OPENING)
    init_app_state()
    _finish_restore()
    jobs.thread("search catch-up", _catch_up_search)
    # A job record still saying "running" belongs to the process that just
    # ended; say so before anything new can be mistaken for it.
    jobruns.mark_interrupted()
    #: **A launch with a password holds its heavy work until the first unlock**
    #: (INBOX 1492: `/auth/unlock` 5072 ms, `/models/status` 3743 ms in the
    #: owner's lag log): the search model's load, the speller, the day's
    #: housekeeping and the queued jobs start after the unlock answer has
    #: gone (core/afterunlock.py), never beside it.
    afterunlock.arm(_has_password())
    #: With no password there is no sign-in to start the quiet window.
    if not _has_password():
        model_gate.app_started()
    # The durable jobs (core/jobstore.py): the readings and filings a closed
    # or killed process left queued or half done are queued again, once.
    afterunlock.defer("resume-jobs", jobs.resume)
    from tessellate.api import import_resume, routes_import

    if import_resume.look(Path(deps.get_config().data_dir) / routes_import.BATCH_DIR, routes_import.BATCH_KEEP_SECONDS):
        afterunlock.defer("finish-imports", lambda: jobs.thread("finish an import", routes_import.finish_left))
    ledger_path = deps.get_config().data_dir / egress.LEDGER_NAME
    # Keep the ledger current as connections happen, not only on a receipt
    # read and at a clean shutdown, so a killed process loses at most
    # `egress.FLUSH_DELAY` of what it saw.
    egress.configure(ledger_path)
    egress.set_offline_lock(bool(deps.get_config().get_preference("offline_lock", False)))
    from tessellate.core import bundled_extras

    bundled_extras.settle_earlier_answer(deps.get_config())
    # The bin purge, the event-log compaction and the daily backup used to
    # run here, before the port opened: measured 4.45 s from launch to first
    # byte at 5,000 notes, the day's first launch copying the whole database
    # first (audit 2026-10-05, ARCH-19). They start from `lifespan` below, on
    # a thread, once the server is answering; each is safe beside requests
    # (a backup is SQLite's online backup, the purge and the compaction are
    # ordinary transactions).
    # The terminal's answer to "check for updates automatically?" (start.sh
    # asks before there is a Python to write it down; routes_update).
    routes_update.apply_launcher_choice(deps.get_config())
    startup_status.set_phase(startup_status.SERVICES)
    _start_searxng_if_asked()
    _start_autonomous_loop()
    briefing.configure(deps.get_config())  # the scheduled briefing's check, only when it is on (L-general-749)
    startup_status.set_phase(startup_status.SEARCH)
    # The session factory is handed in so embeddings never has to import the
    # dependency container that imports it.
    # INBOX 509: off loads it on first use instead (a lighter start; the
    # first note waits the model's cold load, about 7 s, to be filed).
    from tessellate.ai import clock_words, recognise

    #: The season setting and the locale the browser last reported, before the
    #: first question reads "last summer" (Settings, Calendar, Seasons).
    recognise.configure_hemisphere(
        deps.get_config().get_preference("season_hemisphere", "auto"),
        deps.get_config().get_preference("season_locale", ""),
    )
    from tessellate.search import query as search_query

    recognise.configure_date_order(deps.get_config().get_preference("date_order", "auto"))
    from tessellate.ai import recognise_holidays

    recognise_holidays.configure_holiday_region(deps.get_config().get_preference("holiday_region", ""))
    clock_words.configure_time_format(deps.get_config().get_preference("time_format", "auto"))
    from tessellate.ai import currency_rates

    currency_rates.configure_rates(deps.get_config().get_preference("currency_rates", {}))
    search_query.configure_before(deps.get_config().get_preference("before_includes_day", False))
    if deps.get_config().get_preference("warm_search_model_at_launch", True):
        afterunlock.defer("search-warmup", _warm_search_at_launch)
        afterunlock.defer("reads-warmup", _warm_reads, gentle=True)
        afterunlock.again("reads-again", _reads_emptied, _warm_reads, gentle=True)
    #: Before the tidy warm-up, whose duplicate scan takes a minute in a big notebook: a first save waits for whatever
    #: of the filing read is left, and contacts from before wait to be joined. With no lock screen, housekeeping does both.
    if afterunlock.armed():
        afterunlock.defer("filing-read", _read_notes_for_filing)
        afterunlock.defer("contact-join", _join_contacts_to_notes)
    afterunlock.defer("tidy-warmup", _warm_tidy_at_launch)
    # The filing model's warm-up and the retry of stand-ins are *not* started
    # here: `create_app` runs for every test app too, and a model call at
    # construction was an extra round on every fake model in the suite. The
    # page asks for both once it is unlocked (`POST /models/warm-filing`).
    startup_status.set_phase(startup_status.SERVING)
    return ledger_path


def _catch_up_search() -> None:
    """The index's catch-up with an older version's notebook, off the start path (L-general-7503)."""
    try:
        deps.get_db().catch_up_search_index()
    except Exception:  # noqa: BLE001  # search still answers from the index as it was; the next start tries again
        logging.getLogger("tessellate.startup").warning("The search index was not caught up this start", exc_info=True)


def _has_password() -> bool:
    """Whether this notebook has a password to give (a lock screen to wait
    for). An unreadable database answers no: the work then runs at launch."""
    try:

        from tessellate.repo import chat_pool as chat_pool_repo

        with deps.get_db().session() as session:
            return chat_pool_repo.has_user(session)
    except Exception:  # noqa: BLE001  # nothing to wait for is the old behaviour
        logging.getLogger(__name__).debug("_has_password: nothing to wait for is the old behaviour", exc_info=True)
        return False


def _warm_extras_footprints() -> None:
    """Read the installed extras' sizes on a thread at launch, so the first Settings open finds them
    cached (L-general-566)."""
    from tessellate.core import extras

    jobs.thread("extras-footprints", extras.warm_footprints)


def _warm_tidy_at_launch() -> None:
    """The Notes badge's first `GET /tidy`, paid after the boot reads settle
    rather than queued behind them (L-general-1112). On a thread: with no password this is called inside the
    launch, where waiting for a turn was 450 of the 980 ms before the first page."""
    from tessellate.core import power

    def warm() -> None:
        from tessellate.api import routes_tidy

        with afterunlock.turn():
            routes_tidy.warm_summary()

    if power.allowed("warmup"):
        jobs.thread("tidy-warmup", warm)


def _warm_reads() -> None:
    """What the answers read of every note, before anybody asks."""
    from tessellate.ai import warm_reads
    from tessellate.core import power

    if power.allowed("warmup"):
        #: These put their own readings on `warm_reads.READERS` as they load. The routes load behind the lock screen, and a
        #: quick unlock came before them: the first look at Still open and the first question then read every note.
        from tessellate.api import chat_pool, routes_still_open  # noqa: F401

        warm_reads.warm_in_background(deps.get_db().session)


def _reads_emptied() -> bool:
    """A lock lets go of all that was read of the notes, so the unlock after it reads them again behind the page, as the
    first one did (L-general-8551)."""
    from tessellate.ai import warm_reads

    return warm_reads.emptied()


def _warm_search_at_launch() -> None:
    """The search model's load (the session factory is handed in so
    embeddings never has to import the dependency container) and the speller's
    lists and the UK/US pairs (INBOX 895), about a second built once on the
    job pool, so the first question does not wait for them."""
    from tessellate.core import power

    if not power.allowed("warmup"):
        return
    embeddings.start_warmup(deps.get_embeddings(), deps.get_db().session)
    from tessellate.ai import spelling

    spelling.warm_in_background()


class Layer(NamedTuple):
    """One middleware: what it is, the options it is built with (a callable, so each app
    gets its own), and why it sits where it does."""

    cls: type
    options: Callable[[], dict]
    reason: str


# **Compression goes on FIRST, which means innermost, and the ordering is
# load-bearing rather than stylistic.** Both middlewares below are
# `BaseHTTPMiddleware`, and that base class re-wraps every response it
# handles as a *streaming* response. Starlette's gzip only consults
# `minimum_size` on a response it can measure, a stream has no length to
# measure: so a gzip layer placed outside either of them compresses
# everything regardless of size. Measured while adding this: with gzip
# outermost, `GET /health` (70 bytes) and `GET /tags` (2 bytes) both came
# back `content-encoding: gzip`, i.e. spending CPU to make small responses
# larger, with `minimum_size` silently doing nothing. Innermost, gzip sits
# against the routers and the static mount and sees real `Content-Length`
# headers, so the threshold works.
#
# **Why compression matters here at all, given it is localhost.**
# `app.js` is over a megabyte of unminified source and there is no bundler
# and no minifier by design (CLAUDE.md: "no build step"), so this is the
# only remaining lever on transfer size. It is not really about the wire:
# the desktop shell is a WebView with its own cache, and `GET /entries`
# hands back up to a thousand full note bodies per page.
#
# **Streaming was checked, not assumed**, this app has three streaming
# endpoints (chat in `routes_chat`, the weekly digest in `routes_insights`,
# the live log in `routes_settings_logs`), and "gzip buffers a stream into
# uselessness" is true of some implementations. Starlette's is not one:
# `GZipResponder._compress_body` flushes with `Z_SYNC_FLUSH` on every chunk
# carrying `more_body`, so each chunk still leaves the server as it is
# produced. `text/event-stream` is already in Starlette's own exclusion
# list; the two NDJSON streams are not, so they are named explicitly, 
# which keeps those two responses byte-identical to what they were before
# this existed.
#
# `compresslevel=6`, not the library default of 9: 9 costs meaningfully
# more CPU for a few percent of size on text, and this is a single process
# serving one user who is usually running a local model on the same machine.
#
# On BREACH: the attack needs compression *plus* a secret in the response
# *plus* attacker-controlled reflection, and the last two legs are absent
# here: the auth token travels in a header rather than a cookie (see this
# module's docstring) and `OriginCheckMiddleware` already refuses
# cross-origin requests outright, so there is no third party in a position
# to make the guesses the attack is built from.
#:
#: Innermost first: Starlette wraps each one added around the last, so the LAST row is the
#: outermost and runs first. `tests/test_middleware_table_1031.py` holds the order and that
#: every row has its reason (ARCH-22, audit 1031 AR9).
MIDDLEWARE: tuple[Layer, ...] = (
    Layer(
        GZipMiddleware,
        lambda: dict(
            minimum_size=500,
            compresslevel=6,
            exclude_content_types=(
                *DEFAULT_EXCLUDED_CONTENT_TYPES,
                "application/x-ndjson",
                # The grammar checker's 15.9 MB binary (INBOX 401). Measured on
                # loopback: 755 ms to gzip it on every cold fetch against 60 ms
                # to send it as it is, so compressing it made the first check
                # slower by the whole difference. Never compressed *here*: the
                # precompressed cache (`RevalidatedStatic._precompressed`) gzips
                # it once per version and this middleware passes that through.
                "application/wasm",
            ),
        ),
        "Innermost, so it sees real Content-Length headers and its minimum_size works (above).",
    ),
    Layer(security.OriginCheckMiddleware, dict, "Refuses a cross-origin request before anything reads it."),
    Layer(vault_scope.VaultScope, dict, "Who is asking, for the vault's per-session grants."),
    Layer(shortcut_scope.ShortcutScope, dict, "The person's own shortcuts, for the answers that name keys."),
    Layer(locale_scope.LocaleScope, dict, "The browser's own language and region, for the days in every sentence."),
    Layer(security.HostCheckMiddleware, dict, "LAN mode's rebinding guard: a no-op on loopback (core/netbind.py)."),
    Layer(SpaceGuard, dict, "Refuses a request whose workspace header names no space (422, audit 1031 BK3)."),
    Layer(RequestPulse, dict, "Counts requests in flight, which a restore waits on."),
    Layer(
        security.BodyCapMiddleware,
        dict,
        "Outside the Host and Origin checks, so a refused request is never read either; the security headers are outside every row (`_App`), so a 413 still carries them (SEC-06).",
    ),
    Layer(
        versioning.ApiVersionMiddleware,
        dict,
        "Outermost, so every check above sees the path without its /api/v1 and an agent-named request is named for everything inside it (H4).",
    ),
)


class _App(FastAPI):
    """FastAPI with the security headers around its whole stack (L-general-3826).

    A row of `MIDDLEWARE` can not do it: FastAPI puts its catch-all for an
    unexpected exception, and its own body limit, outside every added layer, so
    the 500 they answer left with no policy and no `nosniff`."""

    def build_middleware_stack(self):  # noqa: ANN201  # an ASGI app
        # Tracks index.html rather than freezing one policy at startup, see
        # CspForPage for the reported bug that caused ("blocked
        # script-src-elem: inline" after any frontend update, until restart).
        return security.SecurityHeadersMiddleware(
            super().build_middleware_stack(), csp=security.CspForPage(FRONTEND_DIR / "index.html")
        )


def _add_middleware(app: FastAPI) -> None:
    """The stack in `MIDDLEWARE` order, innermost first."""
    for layer in MIDDLEWARE:
        app.add_middleware(layer.cls, **layer.options())


def __getattr__(name: str):
    """`ROUTERS`, the table as (router, gate) pairs, for the tests that hold the table to
    the routers: built on reading, because building it imports every route module."""
    if name == "ROUTERS":
        return tuple((row.router(), row.gate) for row in ROUTER_ROWS)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def _first_segment(path: str) -> str:
    return "/" + path.lstrip("/").split("/", 1)[0]


def _runs_nothing(lifespan) -> bool:  # noqa: ANN001  # a FastAPI lifespan context
    """Whether it is FastAPI's own empty one, or several of them merged (a router that includes others)."""
    if type(lifespan).__name__ == "_DefaultLifespan":
        return True
    merged = getattr(lifespan, "__wrapped__", None)
    return getattr(merged, "__name__", "") == "merged_lifespan" and all(_runs_nothing(cell.cell_contents) for cell in merged.__closure__ or ())


class _LazyRouters(BaseRoute):
    """Includes each router of `ROUTER_ROWS` at the first request that could reach it
    (L-world-class-230). It sits in `app.routes` where the table's routers used to start
    and never matches itself: its `matches` includes the rows whose segments the path
    starts with, in place, right after itself and in table order, and Starlette's router,
    which is part-way through `app.routes` at that moment, tries them next. A row only
    ever serves paths under its own segments, so a row not yet included cannot have
    claimed the path first, and the table's order still decides. Each router is included
    by `app.include_router` with its row's gate, exactly as before, so the unlock and every
    middleware layer apply to it the same. `load_all` is the eager mode: tests, `/openapi.json`."""

    def __init__(self, app: FastAPI, gates: dict[str, list]) -> None:
        self.app = app
        self.gates = gates
        self.loaded = [False] * len(ROUTER_ROWS)
        # Rows tried, whether or not they came in: a row that failed to import is logged
        # once and not retried at every request.
        self.settled = [False] * len(ROUTER_ROWS)
        self._tools_ready = False
        self._tools_lock = threading.Lock()
        self.by_segment: dict[str, list[int]] = {}
        for index, row in enumerate(ROUTER_ROWS):
            for segment in row.segments.split():
                self.by_segment.setdefault(segment, []).append(index)
        self._lock = threading.Lock()

    def pending(self, scope) -> list[int]:
        """The rows that could serve this request and have not been tried yet."""
        if scope["type"] not in ("http", "websocket"):
            return []
        return [i for i in self.by_segment.get(_first_segment(get_route_path(scope)), ()) if not self.settled[i]]

    def matches(self, scope):
        # `off_loop` has normally imported them already; this is the in-place fallback.
        if indexes := self.pending(scope):
            self.load(indexes)
        return Match.NONE, {}

    def off_loop(self, route):
        """`route` (the router's own dispatch) behind an import of the request's rows in a worker
        thread (L-general-435): imported in `matches`, on the event loop, one module's import held
        every other request, and at start the owner's three first requests took 3.3 to 4.1 s."""

        async def load_then_route(scope, receive, send) -> None:
            if indexes := self.pending(scope):
                await run_in_threadpool(self.load, indexes)
            await route(scope, receive, send)

        return load_then_route

    def _load_tools(self) -> None:
        """Once, before any route here can answer: the agent's tool table, what importing it registers (a goal's
        reminder listener, the bin's restores) and the outside tools switched on (L-chat-2033, none under the
        Offline lock). Half a second of the start, so it follows the port opening (L-general-6366): the launch
        warm-up or the first request pays it, never the wait for the window."""
        with self._tools_lock:
            if self._tools_ready:
                return
            try:
                from tessellate.ai import mcp_tools

                mcp_tools.sync()
                self._tools_ready = True
            except Exception:  # noqa: BLE001  # the rows still come in; a row that needs it fails and is logged by name
                logging.getLogger("tessellate.startup").error("the tool table failed to load", exc_info=True)  # tried again next request

    def load(self, indexes) -> None:
        #: The open rows do not wait for it, so an unlock does not (`/mcp`, open too, loads it in its own route).
        if any(ROUTER_ROWS[index].gate != OPEN for index in indexes):
            self._load_tools()
        for index in indexes:
            if self.settled[index]:
                continue
            row = ROUTER_ROWS[index]
            # Imported outside the lock, so a request's own row is not kept waiting
            # behind another module's import (the launch warm-up's `load_all`).
            try:
                router = row.router()
            except Exception:  # noqa: BLE001  # one broken module must not take down the rows after it
                self._log_failure(index, row)
                continue
            with self._lock:
                if self.settled[index]:
                    continue
                routes = self.app.router.routes
                own = self.app.router.lifespan_context
                try:
                    self.app.include_router(router, dependencies=self.gates[row.gate])
                except Exception:  # noqa: BLE001
                    self._log_failure(index, row)
                    continue
                #: FastAPI wraps the app's lifespan once per include, 146 deep at a start; a router with
                #: nothing of its own to run adds only the depth (L-general-7504).
                if _runs_nothing(router.lifespan_context) and not (router.on_startup or router.on_shutdown):
                    self.app.router.lifespan_context = own
                included = routes.pop()
                # In place, not a new list: the request that called `matches` is
                # iterating this very list and must see the router it just included.
                # `include_router` has already marked the routes changed.
                routes.insert(routes.index(self) + 1 + sum(self.loaded[:index]), included)
                self.loaded[index] = True
                self.settled[index] = True

    def _log_failure(self, index: int, row: Row) -> None:
        """Its paths answer 404 from here on, and the log names the module, once, at error
        level, so a broken route module is not a quiet 500 per request or a debug line."""
        self.settled[index] = True
        logging.getLogger("tessellate.startup").error(
            "route module tessellate.api.%s failed to load; its routes are not served",
            row.module,
            exc_info=True,
        )

    def load_all(self, rest: Callable[[], None] | None = None, first: str = "") -> None:
        """Every row. `rest` is called before each one still pending (the launch warm-up's back-off: a request's
        own rows come in by `off_loop`, so nothing waits for this); the rows of the `first` segments go first."""
        early = {i for segment in first.split() for i in self.by_segment.get(segment, ())}
        for index in sorted(range(len(ROUTER_ROWS)), key=lambda i: i not in early):
            if rest is not None and not self.settled[index]:
                rest()
            self.load([index])

    async def handle(self, scope, receive, send) -> None:  # never matched, see `matches`
        raise RuntimeError("the lazy router host never handles a request itself")

    def url_path_for(self, name: str, /, **path_params):
        raise NoMatchFound(name, path_params)


def load_all_routes(app: FastAPI) -> None:
    """Include every router now: what a caller that lists the routes needs first."""
    app.state.lazy_routes.load_all()


def _include_routers(app: FastAPI, locked: list, *, eager: bool) -> None:
    """Every API router in `ROUTER_ROWS` order (a path one claims first wins), each behind
    the gate its row names (ARCH-22), included at its first request unless `eager`."""
    gates = {OPEN: [], LOCKED: locked, MEDIA: [Depends(routes_auth.require_unlock_media)]}
    host = _LazyRouters(app, gates)
    app.router.routes.append(host)
    app.state.lazy_routes = host
    if eager:
        host.load_all()
    else:
        app.router.middleware_stack = host.off_loop(app.router.middleware_stack)

    routes_diag.BUILD["hash"] = lambda: asset_hash(FRONTEND_DIR / "js" / "app.js")


def _own_token_only(given: str | None) -> None:
    """403 unless `given` is the token in this copy's `instance.lock`, compared in constant time."""
    from tessellate.core import instance_lock

    expected = instance_lock.current_token()
    if not expected or not given or not hmac.compare_digest(expected.encode(), given.encode()):
        raise HTTPException(status_code=403, detail="Not this instance's token.")


def _add_instance_routes(app: FastAPI) -> None:
    """Which notebook this server is, and the token-guarded focus and shutdown a second launch uses."""

    @app.get("/instance", tags=["system"])
    def instance() -> dict[str, str]:
        """Which notebook this server is serving, for a launch deciding
        whether a Tessellate already on its port is *this* one (WORLD_CLASS 423
        g). Open like `/health`: the asking process has no session. It carries
        a hash of the resolved data directory (`instance_lock.data_dir_id`),
        never the path."""
        from tessellate.core import instance_lock

        return {
            "app": "Tessellate",
            "data_dir_id": instance_lock.data_dir_id(deps.get_config().data_dir),
        }

    @app.post("/instance/focus", include_in_schema=False)
    def instance_focus(x_instance_token: str | None = Header(default=None)) -> dict[str, bool]:
        """A second launch asking this one to bring its window forward.

        Open like `/health` because the asking process has no session, and
        guarded by something better than one: the token in this server's own
        `instance.lock` (core/instance_lock.py), which only someone who can
        read the data directory has. Compared in constant time. `focused` is
        False on a server started in browser mode, which has no window, and
        the second launch then opens a window onto this server instead.
        """
        from tessellate.core import instance_lock

        _own_token_only(x_instance_token)
        return {"focused": instance_lock.focus()}

    @app.post("/instance/tickets", include_in_schema=False)
    def instance_tickets(x_instance_token: str | None = Header(default=None)) -> dict[str, list[str]]:
        """A second launch about to open a page of this copy: the tickets that show the page is on this computer
        (`core/launch_proof.py`). Guarded like `/instance/focus`. Two, for the carry-over page's two addresses. No header is asked about: the
        filter this is for may mark the second launch's request too, and whoever reads the token reads the notebook."""
        from tessellate.core import launch_proof

        _own_token_only(x_instance_token)
        return {"tickets": [launch_proof.ticket(), launch_proof.ticket()]}

    @app.post("/instance/shutdown", include_in_schema=False)
    def instance_shutdown(
        request: Request, x_instance_token: str | None = Header(default=None)
    ) -> dict[str, bool]:
        """Another copy's Settings, Running copies asking this one to quit
        (INBOX 1641). Guarded like `/instance/focus` by the token in this
        copy's `instance.lock` and per-user record (nothing a web page can
        send or read), and loopback only. The token is the real guard: a
        DNS-rebound page reaches the loopback port as a same-origin request,
        but it can never read the token."""
        from tessellate.api import routes_tasks
        from tessellate.api.this_computer import is_another_device

        _own_token_only(None if is_another_device(request) else x_instance_token)
        routes_tasks.stop_process_soon()
        return {"stopping": True}


def _add_system_routes(app: FastAPI, locked: list) -> None:
    """The few routes the app answers itself: the schema, the static cache,
    health, the single-instance focus and the changelog. ARCH-22."""

    @app.get("/openapi.json", include_in_schema=False, dependencies=locked)
    def openapi_schema() -> JSONResponse:
        """The API schema, for whoever has unlocked the notebook.

        `openapi_url=None` above stops FastAPI serving it to the whole
        network; this is the same document, behind the unlock. Tooling that
        wants it sends `X-Auth-Token` like every other call.
        """
        load_all_routes(app)
        return JSONResponse(app.openapi())

    @app.post("/system/clear-static-cache", tags=["system"], dependencies=locked)
    def system_clear_static_cache() -> dict[str, bool | int]:
        """Settings, Data, Clear app cache: the server's half (its compressed
        copies of the page's own files). Defined here, not in routes_settings,
        because `RevalidatedStatic` lives here and that import would be a cycle."""
        return {"cleared": True, "files": clear_static_cache()}

    @app.get("/mermaid-frame", include_in_schema=False, dependencies=[Depends(routes_auth.require_unlock_media)])
    def mermaid_frame() -> Response:
        """The page the diagram frame loads (frontend/js/mermaid-frame.js).

        A route, not a file under frontend/, because it must answer with a
        policy of its own: the middleware only `setdefault`s the app's policy,
        so this one wins, and `X-Frame-Options` is relaxed to SAMEORIGIN for the
        same reason (the app frames it, nothing else may). Behind the media
        lock like every route (tests/test_every_route_is_locked.py): a frame's
        load carries the media cookie, not the token header.
        """
        return Response(
            content=security.MERMAID_FRAME_HTML,
            media_type="text/html; charset=utf-8",
            headers={
                "Content-Security-Policy": security.MERMAID_FRAME_CSP,
                "X-Frame-Options": "SAMEORIGIN",
                "Cache-Control": "no-cache",
            },
        )

    @app.get("/health", tags=["system"])
    async def health(request: Request) -> dict[str, str | bool]:
        from tessellate.core import build_stamp, database_manager, instance_lock, reminder_notifier, security
        from tessellate.core.config import resolved_data_dir

        if instance_lock.closing():
            # A launch that read this copy as running would open a window onto a server about to go.
            raise HTTPException(status_code=503, detail="Closing.")

        #: The desktop shell and its notifier belong to this computer. A phone
        #: that read `desktop: true` saved its exports onto this disk and
        #: offered "Open folder", which opened Explorer here (the owner,
        #: 2026-10-11); now it downloads to itself like any browser tab.
        here = not is_another_device(request)
        body = {
            "status": "ok",
            "app": "Tessellate",
            "version": __version__,
            # Whether we are being viewed through the pywebview window rather
            # than a browser tab. The frontend needs to know because a
            # `<a download>` click does nothing there, pywebview has no
            # download handler: so exports have to be written by the server
            # instead (§35E). Set by `python -m tessellate --desktop`.
            "desktop": here and os.getenv("TESSELLATE_DESKTOP") == "1",
            # The launcher posts the system notification for a due reminder
            # (core/reminder_notifier.py), so the page does not post a second.
            "os_notify": here and reminder_notifier.active(),
            #: Whether this page can be offered the system's notification
            #: settings (routes_maintenance.py opens them on this computer).
            "notification_settings": here and sys.platform in ("win32", "darwin"),
            #: Whether controls that act on this computer apply to this page.
            "this_computer": here,
            #: The Docker host's own browser: here for every control but those that run a program or open a window.
            "container_host": is_docker_host(request),
            #: Which running copy this is (a hash of its private token, never
            #: the token): Settings, Running copies tells a copy that really
            #: holds its port from a leftover record of one that is gone.
            "instance": instance_lock.current_instance_id(),
            #: The schema update at start did not finish (L-general-2203); a bare boolean, nothing else leaks.
            "update_failed": database_manager.update_state["failed"],
        }
        #: The running build (L-general-6): the commit it came from, when this
        #: process started, which notebook folder (a hash, never the path) and
        #: whether that folder can be written to. Only to this computer or a
        #: signed-in session (review): the route is open, so any device on the
        #: LAN read which commit ran and since when.
        if here or security._session_is_live(request.headers.get("x-auth-token") or ""):
            body.update(
                source_commit=build_stamp.source_commit(),
                source_date=build_stamp.source_date(),
                started_at=build_stamp.STARTED_AT,
                data_dir_id=instance_lock.data_dir_id(resolved_data_dir())[:12],
                data_dir_writable=build_stamp.data_dir_writable(resolved_data_dir()),
            )
        return body

    _add_instance_routes(app)

    # GET /update/check, /update/releases, /update/source-status, and
    # POST /update/apply all live in routes_update.py now, this endpoint
    # used to be defined inline here, but it feeds and is fed by the rest
    # of that module's update machinery, so it moved to sit next to it.

    _add_changelog_route(app, locked)


def _add_changelog_route(app: FastAPI, locked: list) -> None:
    @app.get("/changelog", tags=["system"], dependencies=locked)
    def changelog(offset: int = Query(default=0, ge=0), limit: int = Query(default=60, ge=0, le=2000), cursor: str | None = paging.cursor_param()) -> dict:
        """CHANGELOG.md, so "what changed?" is answerable inside the app.

        Behind the unlock like everything else. It was the one route outside
        `/health`, `/auth` and the lock screen's own assets that answered an
        unauthenticated caller, found by the walk in
        `tests/test_every_route_is_locked.py` rather than by review, which is
        exactly what that test is for. Nothing needs it before unlock: the
        only caller is the About panel (`settings.js`), which opens inside an
        unlocked notebook. It reads a file off disk and hands back its
        contents, so leaving it open on a LAN would be a file read for
        anybody who could reach the port, for a file nobody outside has a
        reason to want.

        The file already exists and is written for people, which is the whole
        argument for serving it rather than maintaining a second in-app list
        that would drift from it (§36E). Read per request rather than cached:
        it changes when the app is updated, and an update replaces the process
        anyway: so a cache would only ever be stale in development.
        """
        # BUNDLE_ROOT rather than three levels up: a packaged build keeps its
        # files in the bundle's own folder, and `tessellate.spec` puts this
        # file there, so the About panel's notes are not empty on Windows.
        path = BUNDLE_ROOT / "CHANGELOG.md"
        try:
            # A response built here is encoded on the worker thread; a returned
            # dict would be encoded on the event loop, and this one is 750 KB
            # (audit 2026-10-05, ARCH-25: 132 ms p50 a call).
            text = path.read_text(encoding="utf-8")
            older = sorted((BUNDLE_ROOT / "docs" / "changelog").glob("20??-??.md"), reverse=True)
            #: A default window of 60 lines (the About panel's own), `limit=0` for the whole file (2.9 MB: L-general-514).
            if not limit:
                return JSONResponse({"markdown": text + "".join(map(_changelog_month, older))})
            # A window of `limit` lines from line `offset`, ended at the next entry or
            # version heading so no bullet is cut; `next` is where the following window
            # starts, null at the end (L-general-120: the whole file is 2.8 MB).
            offset = paging.start(cursor, offset)
            lines = text.split("\n")
            _changelog_reach(lines, older, offset + limit)
            end = min(len(lines), offset + limit)
            while end < len(lines) and not lines[end].startswith(("- ", "## ")):
                end += 1
                #: A window must not end on the loaded text's last line: the next month starts on it.
                _changelog_reach(lines, older, end)
            nxt = end if end < len(lines) or older else None
            headers = {paging.NEXT_CURSOR: paging.offset_cursor(nxt)} if nxt is not None else None
            return JSONResponse({"markdown": "\n".join(lines[offset:end]), "next": nxt}, headers=headers)
        except OSError:
            # A packaged build may not ship it. Missing notes are not an error
            # worth a 500: the About panel just doesn't offer them.
            return {"markdown": ""}


def _changelog_reach(lines: list[str], older: list[Path], end: int) -> None:
    """Read the months before this one (scripts/by_month.py), newest first, only as far as line `end` needs."""
    while older and len(lines) <= end:
        # The last line is what follows the final line break, so the next month starts on it.
        lines[-1:] = (lines[-1] + _changelog_month(older.pop(0))).split("\n")


def _changelog_month(path: Path) -> str:
    """A month's releases, without the file's own title, its links as CHANGELOG.md writes them (scripts/by_month.py)."""
    text = path.read_text(encoding="utf-8")
    return text[text.index("\n## ") + 1:].replace("](../../", "](")


def create_app(*, lazy_routes: bool | None = None) -> FastAPI:
    """The app. `lazy_routes` (L-world-class-230): include each route module at its first
    request (`_LazyRouters`). Off under pytest unless asked, so a test listing `app.routes`
    sees them all, and off with `TESSELLATE_EAGER_ROUTES=1`."""
    if lazy_routes is None:
        lazy_routes = not (
            os.environ.get("PYTEST_CURRENT_TEST") or os.environ.get("TESSELLATE_EAGER_ROUTES") == "1"
        )
    # First, before any singleton is built. This catches `uvicorn … --workers 4`
    # run directly against this factory, which is the only way the app can be
    # started multi-worker: `python -m tessellate` hands uvicorn an app object
    # rather than an import string, and uvicorn cannot fork that.
    deps.refuse_multiple_workers()
    #: Each registers its after-grant step on import, and an unlock can beat the lazy routes that would import it.
    from tessellate.core import sealed_rekey  # noqa: F401
    from tessellate.entry import manager_private, private_once, private_tags  # noqa: F401

    ledger_path = _start_services()

    # **Nothing stopped background work when the app quit, and that was the
    # whole of the bug.** Reported directly: "make sure that if the app is
    # quit, all ai tasks and bg tasks stop as well." `/shutdown`'s own
    # docstring already promised that "lifespan handlers run, and the SearXNG
    # subprocess this app may own is torn down by the code that already knows
    # how", accurately describing a handler that did not exist. Daemon
    # threads do die with the process; a pip subprocess and a SearXNG server
    # do not, and an autonomous pass part-way through writing to the notebook
    # was cut off wherever it happened to be.
    #
    # An async lifespan rather than the deprecated `@app.on_event`, and it
    # yields immediately: everything above already ran at import time, and
    # moving it in here would change when the singletons exist for every
    # caller of `create_app()`, tests included.
    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        # On the pool, not a thread of its own (the THREAD_SITES ratchet in
        # tests/test_flaw_class_lints.py): it is the app's housekeeping, a
        # quiet kind, after the server is up (ARCH-19).
        concurrency.apply_worker_limit()
        gcpace.fine_clock(jobs.timer)
        if not os.environ.get("PYTEST_CURRENT_TEST"):
            _warm_extras_footprints()
            _prewarm_answers()
        _warm_routes(_app)
        if not os.environ.get("PYTEST_CURRENT_TEST"):
            jobs.thread("spare room", _keep_spare_room)
        wal_flush.start(lambda: deps.get_config().db_path)
        afterunlock.defer("maintenance", lambda: jobs.enqueue("maintenance", _startup_maintenance, name="startup maintenance"))
        afterunlock.defer("daily-backup", daily_backup.start)
        yield
        # Never raises: `stop_all` swallows per-job failures itself, and a
        # shutdown that fails to shut down is worse than one that leaves a
        # line in the log.
        # The registry first (core/background.py): every named worker, the
        # reminder notifier among them, is signalled before anything waits.
        from tessellate.core import background

        background.stop_all()
        jobs.stop_all()
        # The thread Jobs (`jobs.thread`): their watchers name how they
        # stop, and quitting is when to ask.
        jobs.stop_threads()
        # The reminder notifier's loop is a job on that pool, so it is told to
        # end first: otherwise a quit waits the pool's whole deadline for it.
        from tessellate.core import reminder_notifier

        reminder_notifier.stop_running()
        # The captions helper is a child process of ours (INBOX 1777); it also
        # exits when its stdin closes, so this is the tidy path, not the only one.
        from tessellate.ai import captions_process

        captions_process.stop()
        # The bounded pool (core/jobs.py) is the other half: `stop_all`
        # handles the jobs that own something interruptible, and this one
        # drops the queue of captions and OCR passes behind it. A deadline
        # rather than a join, because the job in flight may be inside a model
        # call that cannot be interrupted and the workers are daemons: see
        # `jobs.Pool.shutdown`.
        jobs.shutdown(deadline=_JOB_SHUTDOWN_SECONDS)
        # A chat step still in its thread would query a closing database (core/stream_steps.py).
        stream_steps.drain()
        if deps._db is not None:
            deps._db.optimize()
        # The receipt's ledger keeps what this launch saw; the writer thread
        # (`egress.configure`) flushes within a second of a connection and the
        # route on every read, so this is the last drain on a clean quit.
        # The path was taken at startup: by now the app state may be gone.
        egress.flush(ledger_path)

    # No auto-mounted `/docs`, `/redoc` or `/openapi.json`. Two reasons, and
    # the second is the one that matters. The Swagger and ReDoc pages load
    # their scripts from a CDN, which this offline app's own CSP refuses, so
    # they never rendered anyway. And the schema: every route, parameter and
    # model name, 238 paths, was served to anyone who could reach the port,
    # before the unlock: MODERNISATION_AUDIT.md D5, the one security finding
    # in that audit not already handled. The schema is mounted again below,
    # behind the same `locked` dependency every data route carries.
    app = _App(
        title="Tessellate",
        version=__version__,
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        dependencies=[Depends(storable_text)],
    )
    _register_error_handlers(app)
    _add_middleware(app)

    # Everything that touches the user's data sits behind the unlock
    # gate; /auth itself and /health stay open.
    locked = [Depends(require_unlock), Depends(deadline.guard)]
    _include_routers(app, locked, eager=not lazy_routes)
    _add_system_routes(app, locked)

    # The owner's benches (tools/avatar-lab.html, tools/companion-sim.html)
    # are served beside the app so they can load its own renderers from
    # "/"; plain static files, no data behind them.
    tools_dir = FRONTEND_DIR.parent / "tools"
    if tools_dir.is_dir():
        app.mount("/tools", _UnversionedStatic(directory=tools_dir), name="tools")

    # Mounted last so the API routes above always win; html=True makes
    # "/" serve frontend/index.html.
    if FRONTEND_DIR.is_dir():
        app.mount(
            "/", RevalidatedStatic(directory=FRONTEND_DIR, html=True), name="frontend"
        )

    return app
