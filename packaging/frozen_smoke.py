"""Smoke-test a running packaged Tessellate: every asset and the API paths
that only a frozen build can get wrong.

    python packaging/frozen_smoke.py --base http://127.0.0.1:8765 --data-dir DIR
    python packaging/frozen_smoke.py --list          # the derived asset URLs

Run by `.github/workflows/package-check.yml` against the PyInstaller build on
windows-latest, and usable against any server (a source checkout serves the
same answers, apart from the bundled search model: `--no-meaning`). Standard library only, so it runs on the runner's Python with
nothing installed.

**The asset list is read from the code, not written here.** The page fetches
most of its scripts and stylesheets after boot (`LAZY_MODULES` in
`frontend/js/app.js`, a worker's URL in another file), and none of those are
in `index.html`, so a smoke that checked the page's own references proved
nothing about them. `asset_urls()` parses `LAZY_MODULES` and every quoted
local asset path in the frontend's scripts, so a file that moves into or out
of a bundle is checked the next run without anyone editing this file.
`tests/test_frozen_packaging.py` checks the same list against the files on
disk.

Every failure is one line naming the URL or endpoint, and the exit code is
the number of failures (capped at 100), so the CI log says what broke.
"""

from __future__ import annotations

import argparse
import ast
import base64
import fnmatch
import hashlib
import io
import json
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch_bundled  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"

#: A local asset path as a string literal in the frontend's code: a quote, a
#: root-relative path under one of the served folders, a file extension, and
#: the closing quote straight after (so a selector such as
#: `script[src*="/js/app.js?"]` is not read as a URL).
_LITERAL = re.compile(
    r"""["'`](/(?:js|css|vendor|board-library)/[A-Za-z0-9_./-]+\.[A-Za-z0-9]+)["'`]"""
)
#: `src="/..."` and `href="/..."` in index.html, query string dropped.
_PAGE_REF = re.compile(r"""(?:src|href)="(/[^"?#]+\.(?:js|css|mjs))(?:\?[^"]*)?\"""")

#: Fetched by URL from inside other files (a worker, a font face, the
#: grammar checker's binary), each named here because what names them is
#: not a string this parser reads.
EXTRA_ASSETS = (
    "/vendor/harper/harper_wasm_slim_bg.wasm",
    "/vendor/phosphor/Phosphor.woff2",
    "/manifest.webmanifest",
    "/sw.js",
    "/favicon.svg",
    # The diagram frame's page is a route (security.MERMAID_FRAME_HTML), so its two
    # scripts are named here.
    "/js/mermaid-frame.js",
    "/vendor/mermaid/mermaid.min.js",
    # The desk companion asks the app window for it by name (overlay/capture.py), not the page.
    "/js/desk-frames.js",
    # The grammar worker imports it as a module (INBOX 1731), not the page.
    "/js/spell-second.js",
)


def lazy_module_urls(entries_js: str) -> list[str]:
    """Every file named in lazy-entries.js's `const LAZY_MODULES = { ... };` and `Object.assign(LAZY_MODULES, {...});`, in order.

    Raises when the table is missing or empty, so renaming it fails the smoke
    and the test loudly rather than checking nothing."""
    start = entries_js.find("const LAZY_MODULES = {")
    if start == -1:
        raise ValueError("frontend/js/lazy-entries.js has no `const LAZY_MODULES = {` table")
    end = entries_js.find("\n};", start)
    if end == -1:
        raise ValueError("LAZY_MODULES in frontend/js/lazy-entries.js has no closing `};` at column 0")
    block = entries_js[start:end]
    start = entries_js.find("Object.assign(LAZY_MODULES, {")
    if start != -1:
        block += entries_js[start : entries_js.find("\n});", start)]
    urls = [m.group(1) for m in _LITERAL.finditer(block)]
    if not urls:
        raise ValueError("LAZY_MODULES in frontend/js/lazy-entries.js names no files")
    return list(dict.fromkeys(urls))


def code_literal_urls() -> list[str]:
    """Every quoted local asset path in the frontend's own scripts."""
    found: dict[str, None] = {}
    for path in sorted((FRONTEND / "js").glob("*.js")) + [FRONTEND / "sw.js"]:
        for match in _LITERAL.finditer(path.read_text(encoding="utf-8")):
            found[match.group(1)] = None
    return list(found)


def screensaver_urls(entries_js: str, list_js: str) -> list[str]:
    """The screensaver's files are named by word, not by path: the drawing set in lazy-entries.js
    and each scene's `files` in screensaver-list.js. Both loaders build `/js/screensaver-<word>.js`."""
    draw = re.search(r"LAZY_MODULES\.screensaverDraw = \[([^\]]*)\]\.map", entries_js)
    scenes = re.findall(r'"files": \[([^\]]*)\]', list_js)
    if not draw or not scenes:
        raise ValueError("the screensaver's file words were not found in lazy-entries.js and screensaver-list.js")
    words = re.findall(r'"([a-z0-9-]+)"', ",".join([draw[1], *scenes]))
    return [f"/js/screensaver-{word}.js" for word in dict.fromkeys(words)]


def page_urls(html: str) -> list[str]:
    #: The new design's files stand in one attribute, which theme-boot.js reads when that design is chosen.
    chosen = [ref.split("?")[0] for refs in re.findall(r'data-blend="([^"]*)"', html) for ref in refs.split()]
    return list(dict.fromkeys(_PAGE_REF.findall(html) + chosen))


def asset_urls() -> list[str]:
    """What the smoke fetches besides the page's own references."""
    entries_js = (FRONTEND / "js" / "lazy-entries.js").read_text(encoding="utf-8")
    urls = lazy_module_urls(entries_js) + code_literal_urls() + list(EXTRA_ASSETS)
    urls += screensaver_urls(entries_js, (FRONTEND / "js" / "screensaver-list.js").read_text(encoding="utf-8"))
    # The other pages (the capture window, the web clipper) and theirs.
    for page in sorted(FRONTEND.glob("*.html")):
        if page.name == "index.html":
            continue
        urls.append(f"/{page.name}")
        urls += page_urls(page.read_text(encoding="utf-8"))
    return list(dict.fromkeys(urls))


def static_mime_types() -> dict[str, str]:
    """`STATIC_MIME_TYPES` from `api/app.py`, read without importing it."""
    tree = ast.parse((ROOT / "src" / "tessellate" / "api" / "app.py").read_text(encoding="utf-8"))
    for node in tree.body:
        target = getattr(node, "target", None) or (getattr(node, "targets", None) or [None])[0]
        if isinstance(target, ast.Name) and target.id == "STATIC_MIME_TYPES":
            return ast.literal_eval(node.value)
    raise ValueError("api/app.py has no STATIC_MIME_TYPES")


def expected_type(url: str, types: dict[str, str]) -> str | None:
    return types.get(Path(urllib.parse.urlparse(url).path).suffix.lower())


def source_version() -> str:
    text = (ROOT / "src" / "tessellate" / "__init__.py").read_text(encoding="utf-8")
    match = re.search(r'^__version__ = "([^"]+)"', text, re.MULTILINE)
    if not match:
        raise ValueError("src/tessellate/__init__.py has no __version__")
    return match.group(1)


def alembic_head() -> str:
    """The one revision no other revision names as its parent."""
    revisions: set[str] = set()
    parents: set[str] = set()
    for path in (ROOT / "migrations" / "versions").glob("*.py"):
        text = path.read_text(encoding="utf-8")
        rev = re.search(r'^revision[^=]*=\s*["\']([0-9a-f]+)["\']', text, re.MULTILINE)
        down = re.search(r"^down_revision[^=]*=\s*(.+)$", text, re.MULTILINE)
        if rev:
            revisions.add(rev.group(1))
        if down:
            parents.update(re.findall(r"[0-9a-f]{8,}", down.group(1)))
    heads = sorted(revisions - parents)
    if len(heads) != 1:
        raise ValueError(f"expected one Alembic head, found {heads}")
    return heads[0]


# --- HTTP ---------------------------------------------------------------------

_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class Reply:
    def __init__(self, status: int, headers: dict[str, str], body: bytes) -> None:
        self.status = status
        self.headers = headers
        self.body = body

    @property
    def type(self) -> str:
        return self.headers.get("content-type", "")

    def json(self):
        return json.loads(self.body.decode("utf-8"))


def request(base: str, path: str, *, method: str = "GET", body=None, token: str = "", timeout: float = 60, raw=None) -> Reply:
    """`body` is sent as JSON, `raw` as `(bytes, content type)`."""
    data = None
    headers = {"Accept-Encoding": "identity"}
    if raw is not None:
        data, headers["Content-Type"] = raw
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["X-Auth-Token"] = token
    req = urllib.request.Request(base + path, data=data, method=method, headers=headers)
    try:
        with _OPENER.open(req, timeout=timeout) as response:
            reply = Reply(response.status, {k.lower(): v for k, v in response.headers.items()}, response.read())
    except urllib.error.HTTPError as exc:
        reply = Reply(exc.code, {k.lower(): v for k, v in exc.headers.items()}, exc.read())
    except OSError as exc:
        reply = Reply(0, {}, str(exc).encode("utf-8", "replace"))
    return reply


def wait_until_up(base: str, seconds: float) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        reply = request(base, "/health", timeout=3)
        if reply.status == 200:
            return True
        time.sleep(1)
    return False


# --- checks -------------------------------------------------------------------


def check_assets(base: str, fail) -> int:
    """The page, everything it references, and every lazily loaded file, each
    answered 200 with the type the window insists on (a script served as
    text/plain is refused under nosniff)."""
    types = static_mime_types()
    page = request(base, "/")
    if page.status != 200:
        fail(f"GET / answered HTTP {page.status}")
        return 0
    html = page.body.decode("utf-8", "replace")
    urls = page_urls(html)
    if len(urls) < 10:
        fail(f"GET / references only {len(urls)} scripts and stylesheets")
    urls += [url for url in asset_urls() if url not in urls]
    for url in urls:
        reply = request(base, url)
        want = expected_type(url, types)
        if reply.status != 200:
            fail(f"asset {url}: HTTP {reply.status} (missing from the bundle?)")
        elif want and not reply.type.lower().startswith(want):
            fail(f"asset {url}: served as {reply.type or 'no type'}, expected {want}")
        elif not reply.body:
            fail(f"asset {url}: empty body")
    sandbox = request(base, "/documents/run-sandbox")
    if sandbox.status != 200:
        fail(f"GET /documents/run-sandbox answered HTTP {sandbox.status}")
    return len(urls)


def sign_in(base: str, password: str, fail) -> str:
    status = request(base, "/auth/status")
    setup = status.status == 200 and bool(status.json().get("setup_required"))
    reply = request(base, "/auth/setup" if setup else "/auth/unlock", method="POST", body={"password": password})
    if reply.status != 200:
        # One of the two always applies; try the other before failing.
        reply = request(base, "/auth/unlock" if setup else "/auth/setup", method="POST", body={"password": password})
    if reply.status != 200:
        fail(f"POST /auth/setup and /auth/unlock: HTTP {reply.status} {reply.body[:200]!r}")
        return ""
    return reply.json().get("token", "")


NOTE = "Packaging smoke note about zebras"


def seed(base: str, password: str, fail) -> None:
    """Sign in and write one note: what the upgrade check later expects to
    find, written by the older build."""
    token = sign_in(base, password, fail)
    if not token:
        return
    created = request(base, "/entries", method="POST", token=token, body={"content": NOTE, "tags": ["smoke"]})
    if created.status not in (200, 201):
        fail(f"POST /entries: HTTP {created.status} {created.body[:200]!r}")


def check_api(base: str, data_dir: Path | None, password: str, expect_note: bool, fail, meaning: bool = True) -> None:
    health = request(base, "/health")
    if health.status != 200:
        fail(f"GET /health: HTTP {health.status}")
        return
    served = health.json().get("version")
    want = source_version()
    if served != want:
        fail(f"GET /health: version {served!r}, but src/tessellate/__init__.py says {want!r}")

    token = sign_in(base, password, fail)
    if not token:
        return

    if not expect_note:
        created = request(base, "/entries", method="POST", token=token, body={"content": NOTE, "tags": ["smoke"]})
        if created.status not in (200, 201):
            fail(f"POST /entries: HTTP {created.status} {created.body[:200]!r}")

    found = request(base, "/search?q=zebras", token=token)
    hits = found.json().get("hits", []) if found.status == 200 else []
    if found.status != 200:
        fail(f"GET /search?q=zebras: HTTP {found.status} {found.body[:200]!r}")
    elif not any("zebras" in (hit.get("snippet", "") + hit.get("title", "")) for hit in hits):
        fail(f"GET /search?q=zebras: the smoke note is not among {len(hits)} hits")

    # A question about the notebook's shape is counted from rows, no model.
    stats = request(base, "/chat", method="POST", token=token, body={"question": "what are my most common tags"})
    if stats.status != 200:
        fail(f"POST /chat (a stats question): HTTP {stats.status} {stats.body[:200]!r}")
    else:
        answer = stats.json()
        # The tag is checked only where this run wrote the note: an older
        # build that seeded it may have filed its tags differently.
        counted = answer.get("search_mode") == "stats"
        if not counted or (not expect_note and "smoke" not in (answer.get("ai_response") or "")):
            fail(f"POST /chat (a stats question): not answered by counting: {str(answer)[:300]}")

    export = request(base, "/export/backup", token=token)
    if export.status != 200:
        fail(f"GET /export/backup: HTTP {export.status}")
    else:
        try:
            names = zipfile.ZipFile(io.BytesIO(export.body)).namelist()
        except zipfile.BadZipFile:
            names = []
        if not any(name.endswith(("tessellate.db", "memorymap.db")) for name in names):  # brand: keep
            fail(f"GET /export/backup: not a zip with the database in it ({names[:5]})")

    for body, label in (({}, "plain"), ({"password": "smoke-password-123"}, "sealed")):
        bundle = request(base, "/backups/bundle", method="POST", token=token, body=body)
        if bundle.status != 200 or len(bundle.body) < 200:
            fail(f"POST /backups/bundle ({label}): HTTP {bundle.status}, {len(bundle.body)} bytes")

    snapshot = request(base, "/backups", method="POST", token=token)
    if snapshot.status not in (200, 201):
        fail(f"POST /backups: HTTP {snapshot.status} {snapshot.body[:200]!r}")
    elif data_dir is not None:
        name = snapshot.json().get("name", "")
        if not (data_dir / "backups" / name).is_file():
            fail(f"POST /backups: {name!r} is not in {data_dir / 'backups'}")

    changelog = request(base, "/changelog", token=token)
    if changelog.status != 200 or len(changelog.json().get("markdown", "")) < 1000:
        fail(f"GET /changelog: HTTP {changelog.status}, the release notes are missing")

    # The library's own language files, which PyInstaller does not see it open.
    for path in ("/timeline/holidays?start=2026-01-01&end=2026-12-31&locale=en-US", "/timeline/holidays/regions?locale=en-AU"):
        days = request(base, path, token=token)
        if days.status != 200 or not (days.json().get("holidays") or days.json().get("regions")):
            fail(f"GET {path}: HTTP {days.status} {days.body[:200]!r}")

    extras = request(base, "/extras", token=token)
    if extras.status != 200:
        fail(f"GET /extras: HTTP {extras.status}")

    if meaning:
        check_meaning(base, token, fail)
        if reads_pictures():
            check_reading(base, token, fail)

    if data_dir is not None:
        check_alembic(data_dir, fail)


#: The first is the one the question must find; no word of the question is in it.
MEANING_NOTES = (
    "The cat slept on the warm windowsill until dinner.",
    "Quarterly tax return, due at the end of the month.",
    "Replace the worn brake pads before the long drive.",
)
MEANING_QUESTION = "pet napping in sunshine"


def check_meaning(base: str, token: str, fail, seconds: float = 240) -> None:
    """Search by meaning from the copies in the bundle, with the Offline lock on:
    the rows say they came with the app, new notes are indexed without a question
    being asked, and a search finds a note that shares no word with it."""
    extras = request(base, "/extras", token=token)
    rows = {row.get("id"): row for row in extras.json().get("extras", [])} if extras.status == 200 else {}
    for name in ("semantic", "vad", "vad-model"):
        row = rows.get(name, {})
        if not (row.get("bundled") and row.get("installed")):
            fail(f"GET /extras: {name} did not come with the app ({str(row)[:200]})")

    locked = request(base, "/preferences", method="PUT", token=token, body={"offline_lock": True})
    if locked.status != 200:
        fail(f"PUT /preferences (offline_lock): HTTP {locked.status} {locked.body[:200]!r}")
        return
    try:
        for content in MEANING_NOTES:
            created = request(base, "/entries", method="POST", token=token, body={"content": content})
            if created.status not in (200, 201):
                fail(f"POST /entries: HTTP {created.status} {created.body[:200]!r}")
        status: dict = {}
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            polled = request(base, "/models/status", token=token)
            if polled.status == 404:
                fail("GET /models/status: HTTP 404")
                return
            status = polled.json() if polled.status == 200 else {}
            covered = status.get("embedding_coverage") or {}
            if status.get("embedding_ready") and covered.get("total") and covered["indexed"] >= covered["total"]:
                break
            time.sleep(1)
        else:
            fail(
                f"search by meaning: the notes were not indexed in {seconds:.0f} s, "
                f"{status.get('embedding_coverage')}, {status.get('embedding_error')}"
            )
            return
        query = urllib.parse.urlencode({"semantic": "true", "q": MEANING_QUESTION})
        found = request(base, f"/entries?{query}", token=token)
        best = (found.json() or [{}])[0].get("content", "") if found.status == 200 else ""
        if best != MEANING_NOTES[0]:
            fail(f"search by meaning: HTTP {found.status}, the best match for {MEANING_QUESTION!r} is {best[:120]!r}")
    finally:
        # The next step installs packages into this same data dir.
        request(base, "/preferences", method="PUT", token=token, body={"offline_lock": False})


#: A picture of two printed lines, 300 by 90 pixels, black and white.
PICTURE = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAASwAAABaAQAAAAAqClawAAACIElEQVR42u2VwWoTURSGv5kGEqG0A24MhGYC7o2uUin2gi58jCz6ABVciGJ7MB"
    "XcmQcQzGO4ELxpN3GVPEDBWwm0y5km4LSkc10kYJPOjIMbFXJWl5+P/95zDudcx5IjQpdcscSW2F/AOnPiOAlzSn946eoNpQC2l88tJ+aFcuE/"
    "CBXh/s4JXQrjvhc+n+estVVdba/XzLrVG49lmy1GvaK5ba9F4IL1+7s/Pq2dCn0qH80GL1g5PpXFS2PlqRJBqQG7hv3a8YFMoH7jbSJQoQ6esn"
    "6AWRG8nr+ITSACH5C6wjEFScz0ghPlQaimynfeUQJvETufngYz5UvrMtFtSDUCinqqNPS31J4Gv3pRNBWZKvNYb9ZbkAGAuIlubXYHGNAE2jHv"
    "5WUMKLOAWZ9IR0CHqE2AtgDRYNGtW9hs33rK/YdswrNa925BoCw3U6j7JQ9fqDdpan20AnjNOcxJ2+Tj1VybPMg1gL2cczpcHJnEKN8L8rjd8f"
    "Jluvyz/kXMOj5wiZUDLtQwy80AsX1NNDBpmDMyaGBCg5EMfvc2N34iQ9VJx66qO4cQAY1IpWPjM7Zh7CKUJB1zuh+2BPicXbfzCi6cOV9BZ2AF"
    "Dz1bg+3sLrwB7Cusn40JdGKRWGVi9hEcdlyuJNtt5nKZlekkIIa4uZfwLV/D1oazkp2nF87aUbDecss23iPURbZtQgQusOqpt4DTSjdb7pAl9v"
    "9iPwG8wt9LEmSYPwAAAABJRU5ErkJggg=="
)
PICTURE_SAYS = "Zebra crossing\nTotal 48.21"


def reads_pictures() -> bool:
    """Whether this build carries the reader of text in pictures: the pins say which do."""
    pins = json.loads(fetch_bundled.PINS.read_text(encoding="utf-8"))["models"]
    return any(m["id"] == "ocr-text" and fetch_bundled.carried(m, fetch_bundled.system()) for m in pins)


def _send_picture(base: str, token: str) -> Reply:
    edge = "smoke-picture-edge"
    head = f'--{edge}\r\nContent-Disposition: form-data; name="file"; filename="smoke.png"\r\nContent-Type: image/png\r\n\r\n'
    return request(
        base, "/media/upload", method="POST", token=token,
        raw=(head.encode() + PICTURE + f"\r\n--{edge}--\r\n".encode(), f"multipart/form-data; boundary={edge}"),
    )


def check_reading(base: str, token: str, fail) -> None:
    """Text in a picture, read by what is in the bundle with the Offline lock on: nothing to install and
    nothing fetched (L-general-3390)."""
    extras = request(base, "/extras", token=token)
    rows = {row.get("id"): row for row in extras.json().get("extras", [])} if extras.status == 200 else {}
    row = rows.get("rapidocr", {})
    if not (row.get("bundled") and row.get("installed")):
        fail(f"GET /extras: rapidocr did not come with the app ({str(row)[:200]})")
    request(base, "/preferences", method="PUT", token=token, body={"offline_lock": True})
    try:
        sent = _send_picture(base, token)
        if sent.status != 200:
            fail(f"POST /media/upload: HTTP {sent.status} {sent.body[:200]!r}")
            return
        read = request(base, f"/media/{sent.json()['id']}/ocr-regions", token=token, timeout=180)
        answer = read.json() if read.status == 200 else {}
        text = "\n".join(region.get("text", "") for region in answer.get("regions", []))
        if text != PICTURE_SAYS:
            fail(f"reading a picture: HTTP {read.status}, read {text[:120]!r}, {str(answer.get('message'))[:200]}")
    finally:
        request(base, "/preferences", method="PUT", token=token, body={"offline_lock": False})


#: What reading a picture opens, by name, beside the pinned models: the native half of each package and
#: RapidOCR's two settings files. One of each pattern has to be in the build.
READER_FILES = (
    "cv2/cv2*.pyd|cv2/cv2*.so", "shapely/lib*.pyd|shapely/lib*.so", "pyclipper/_pyclipper*.pyd|pyclipper/_pyclipper*.so",
    "onnxruntime/capi/onnxruntime_pybind11_state*.pyd|onnxruntime/capi/onnxruntime_pybind11_state*.so",
    "rapidocr/config.yaml", "rapidocr/default_models.yaml",
)
#: Left out on purpose, by size: the package's own models and OpenCV's film decoder.
LEFT_OUT = ("rapidocr/models/*.onnx", "cv2/opencv_videoio_ffmpeg*")


def check_files(folder: Path, system: str, fail) -> int:
    """From the build's own file list: the folder has every pinned model, whole, and what reads a picture,
    so a computer with nothing else on it reads one. Returns how many files were looked at."""
    inside = next((path.parent for path in folder.rglob("bundled-models") if path.is_dir()), None)
    if inside is None:
        fail(f"{folder}: no bundled-models folder")
        return 0
    carried = [m for m in json.loads(fetch_bundled.PINS.read_text(encoding="utf-8"))["models"] if fetch_bundled.carried(m, system)]
    for model in carried:
        for item in model["files"]:
            path = inside / "bundled-models" / model["folder"] / item["name"]
            if not path.is_file():
                fail(f"{model['label']}: {item['name']} is not in the build")
            elif hashlib.sha256(path.read_bytes()).hexdigest() != item["sha256"]:
                fail(f"{model['label']}: {item['name']} is not the pinned file")
    names = [path.relative_to(inside).as_posix() for path in inside.rglob("*") if path.is_file()]
    if any(model["id"] == "ocr-text" for model in carried):
        for wanted in READER_FILES:
            if not any(fnmatch.fnmatch(name, pattern) for name in names for pattern in wanted.split("|")):
                fail(f"reading pictures: {wanted.split('|')[0]} is not in the build")
        for pattern in LEFT_OUT:
            extra = [name for name in names if fnmatch.fnmatch(name, pattern)]
            if extra:
                fail(f"the build carries {extra[0]}, which nothing here uses")
    return len(names)


def check_alembic(data_dir: Path, fail) -> None:
    """The start-up stamp (or upgrade) reached the newest revision: what
    `core/database._ensure_alembic_baseline` logs and swallows when the
    bundle's `alembic.ini` or `migrations/` cannot be read."""
    db = data_dir / "tessellate.db"
    if not db.is_file():
        db = data_dir / "memorymap.db"  # brand: keep, a notebook not yet renamed
    if not db.is_file():
        fail(f"alembic: no database at {db}")
        return
    head = alembic_head()
    # A file URI, so a Windows path (a drive letter, backslashes, a space or
    # a non-ASCII letter) is spelled the way SQLite reads it.
    connection = sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        rows = connection.execute("SELECT version_num FROM alembic_version").fetchall()
    except sqlite3.Error as exc:
        rows = []
        fail(f"alembic: {db} has no alembic_version table ({exc}); the start-up stamp failed")
    finally:
        connection.close()
    if rows and rows[0][0] != head:
        fail(f"alembic: {db} is at {rows[0][0]}, the newest revision is {head}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--base", default="http://127.0.0.1:8765")
    parser.add_argument("--data-dir", type=Path)
    parser.add_argument("--password", default="testpassword123")
    parser.add_argument("--wait", type=float, default=60, help="seconds to wait for /health")
    parser.add_argument("--log", type=Path, help="printed when something fails")
    parser.add_argument("--only", choices=("assets", "api"), help="run one half")
    parser.add_argument("--seed", action="store_true", help="sign in and write one note, nothing else")
    parser.add_argument("--expect-note", action="store_true", help="the note is already there (an upgrade)")
    parser.add_argument("--no-meaning", action="store_true", help="a server with no bundled search model (a source checkout)")
    parser.add_argument("--bundle", type=Path, help="check this build folder's own file list, with no server")
    parser.add_argument("--list", action="store_true", help="print the derived asset URLs and exit")
    args = parser.parse_args(argv)

    if args.list:
        types = static_mime_types()
        for url in asset_urls():
            print(f"{url}\t{expected_type(url, types) or '-'}")
        return 0

    base = args.base.rstrip("/")
    failures: list[str] = []

    def fail(message: str) -> None:
        failures.append(message)
        print(f"FAIL {message}", flush=True)

    if args.bundle:
        print(f"checked {check_files(args.bundle, fetch_bundled.system(), fail)} files")
    elif not wait_until_up(base, args.wait):
        fail(f"GET {base}/health did not answer within {args.wait:.0f} s")
    else:
        if args.seed:
            seed(base, args.password, fail)
        else:
            if args.only in (None, "assets"):
                count = check_assets(base, fail)
                print(f"checked {count} assets")
            if args.only in (None, "api"):
                check_api(base, args.data_dir, args.password, args.expect_note, fail, not args.no_meaning)
    if failures and args.log and args.log.is_file():
        print(f"--- last lines of {args.log} ---")
        print("\n".join(args.log.read_text(encoding="utf-8", errors="replace").splitlines()[-60:]))
    print(f"{len(failures)} failure(s)")
    return min(len(failures), 100)


if __name__ == "__main__":
    sys.exit(main())
