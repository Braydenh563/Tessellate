"""Source text: one test reads the source to find a fetch added outside the limit, which no run can show; the rest are behaviour. One limit for a whole fetch (L-general-3823).

A socket timeout restarts at every byte, so a page that sends one byte now and then held a fetch
for as long as it liked. Every reader of a page, a picture, an icon or a search runs inside
`fetch_deadline.within`, and these drive each against a real slow server on this computer: one
that drips its headers, and one that drips its body.
"""

from __future__ import annotations

import ipaddress
import re
import socket
import threading
import time
from pathlib import Path

import pytest
import requests

from tessellate.api import routes_update
from tessellate.core import extra_downloads, fetch_deadline, webclip, webimage
from tessellate.search import browser_reads, websearch

SRC = Path(__file__).resolve().parents[1] / "src" / "tessellate"
LIMIT = 0.6
#: How long a server drips: far past the limit, so an unbounded fetch is plain to see.
DRIP = 6.0
#: Set by a server that got to drip to its end: nobody hung up on it.
DRIPPED_OUT = threading.Event()


@pytest.fixture
def drip():
    """`drip(head)`: a server that answers `head` at once, then a byte every 50 ms for `DRIP` seconds."""
    stop, servers = threading.Event(), []
    DRIPPED_OUT.clear()

    def start(head: bytes) -> str:
        server = socket.create_server(("127.0.0.1", 0))
        servers.append(server)

        def answer(conn):
            with conn:
                try:
                    conn.recv(65536)
                    conn.sendall(head)
                    until = time.monotonic() + DRIP
                    while time.monotonic() < until and not stop.wait(0.05):
                        conn.sendall(b"a")
                    if not stop.is_set():
                        DRIPPED_OUT.set()
                except OSError:
                    pass  # the reader gave up and closed, which is what the test wants

        def serve():
            while True:
                try:
                    conn, _ = server.accept()
                except OSError:
                    return
                threading.Thread(target=answer, args=(conn,), daemon=True).start()

        threading.Thread(target=serve, daemon=True).start()
        return f"http://127.0.0.1:{server.getsockname()[1]}/page"

    yield start
    stop.set()
    for server in servers:
        server.close()


HEADERS = b"HTTP/1.1 200 OK\r\nX-Slow: "


def _body(kind: str, length: bool = True) -> bytes:
    size = "Content-Length: 5000\r\n" if length else "Connection: close\r\n"
    return f"HTTP/1.1 200 OK\r\nContent-Type: {kind}\r\n{size}\r\n".encode()


@pytest.fixture(autouse=True)
def local(monkeypatch):
    """The address check says yes to this computer, for these tests' own servers only."""
    here = [ipaddress.ip_address("127.0.0.1")]
    monkeypatch.setattr(webclip, "public_addresses", lambda url: here)
    monkeypatch.setattr(websearch, "public_addresses", lambda url: here)
    monkeypatch.setattr(webclip, "CLIP_DEADLINE_SECONDS", LIMIT)
    monkeypatch.setattr(webclip, "ICON_DEADLINE_SECONDS", LIMIT)
    monkeypatch.setattr(webimage, "COVER_DEADLINE_SECONDS", LIMIT)
    monkeypatch.setattr(websearch, "READER_DEADLINE_SECONDS", LIMIT, raising=False)
    monkeypatch.setattr(websearch, "SEARCH_DEADLINE_SECONDS", LIMIT, raising=False)
    monkeypatch.setattr(websearch, "DISCOVERY_DEADLINE_SECONDS", LIMIT, raising=False)


def _quick(call):
    """The call, which must come back while the server is still dripping."""
    try:
        return call()
    finally:
        assert not DRIPPED_OUT.is_set(), f"held to the end of the answer, past a {LIMIT} s limit"


@pytest.mark.parametrize("head", [HEADERS, _body("text/html"), _body("text/html", length=False)])
def test_a_clip_ends_on_time(drip, head):
    with pytest.raises(webclip.ClipRefused, match="too long"):
        _quick(lambda: webclip.fetch_page(drip(head)))


@pytest.mark.parametrize("head", [HEADERS, _body("image/png"), _body("image/png", length=False)])
def test_a_picture_ends_on_time(drip, head):
    with pytest.raises(webclip.ClipRefused, match="too long"):
        _quick(lambda: webimage.fetch_image(drip(head)))


@pytest.mark.parametrize("head", [HEADERS, _body("image/png"), _body("image/png", length=False)])
def test_an_icon_ends_on_time_and_is_no_icon(drip, head):
    assert _quick(lambda: webclip.fetch_icon(drip(head))) == ""


@pytest.mark.parametrize("head", [HEADERS, _body("image/png"), _body("image/png", length=False)])
def test_a_bookmarks_picture_ends_on_time_and_is_no_picture(drip, head):
    assert _quick(lambda: webimage.fetch_cover(drip(head))) == ""


@pytest.mark.parametrize("head", [HEADERS, _body("text/html"), _body("text/html", length=False)])
def test_the_reader_ends_on_time(drip, head):
    with pytest.raises(websearch.WebSearchError, match="too long"):
        _quick(lambda: websearch._fetch_page(drip(head)))


@pytest.mark.parametrize("head", [HEADERS, _body("text/html"), _body("text/html", length=False)])
def test_the_browser_like_reader_ends_on_time(drip, head):
    pytest.importorskip("curl_cffi")
    with pytest.raises(websearch.WebSearchError, match="too long"):
        _quick(lambda: browser_reads.read(drip(head)))


@pytest.mark.parametrize("head", [HEADERS, _body("text/html", length=False)])
def test_a_search_ends_on_time(drip, head, monkeypatch):
    monkeypatch.setattr(websearch, "DDG_URL", drip(head))
    with pytest.raises(websearch.WebSearchError):
        _quick(lambda: websearch._search_duckduckgo("words", 5))
    with pytest.raises(websearch.WebSearchError):
        _quick(lambda: websearch._search_searxng("words", 5, drip(head)))
    assert _quick(lambda: websearch.probe_searxng(drip(head))) is False


@pytest.mark.parametrize("head", [HEADERS, _body("text/plain", length=False)])
def test_a_small_download_ends_on_time(drip, head):
    with pytest.raises(OSError):
        _quick(lambda: extra_downloads.read_small(drip(head), 9000, "a test", seconds=LIMIT))


def test_the_update_check_ends_on_time(drip, monkeypatch):
    monkeypatch.setattr(routes_update, "GITHUB_REPO_API", drip(HEADERS))
    monkeypatch.setattr(routes_update, "GITHUB_DEADLINE_SECONDS", LIMIT)
    with pytest.raises(requests.Timeout):
        _quick(lambda: routes_update._github("/releases"))


def test_a_slow_https_handshake_ends_on_time(drip):
    """The connection is handed from a plain socket to a TLS one part way; the limit reaches both."""
    record = b"\x16\x03\x03\x40\x00"  # a handshake record of 16 KB, its bytes dripped
    with pytest.raises(webclip.ClipRefused, match="too long"):
        _quick(lambda: webclip.fetch_page(drip(record).replace("http:", "https:")))


def test_a_redirect_after_the_limit_is_not_followed(drip):
    """A fetch already over its time opens no new connection."""
    url = drip(_body("text/html"))
    with pytest.raises(fetch_deadline.TookTooLong):
        with fetch_deadline.within(0.05) as limit:
            time.sleep(0.2)
            assert limit.left() == 0
            requests.get(url, timeout=5)


def test_only_the_fetch_inside_is_cut(drip):
    """Another thread's connection, and one opened after the block, keep their own time."""
    url, seen = drip(_body("text/html", length=False)), []

    def other():
        with requests.get(url, stream=True, timeout=5) as response:
            until = time.monotonic() + LIMIT * 2
            for _ in response.iter_content(1):
                if time.monotonic() > until:
                    seen.append("still reading")
                    return

    thread = threading.Thread(target=other)
    thread.start()
    with pytest.raises(fetch_deadline.TookTooLong), fetch_deadline.within(LIMIT):
        requests.get(url, timeout=5)
    thread.join(DRIP)
    assert seen == ["still reading"]


def test_a_fetch_in_time_answers_and_leaves_nothing_behind(drip):
    before = threading.active_count()
    with fetch_deadline.within(5) as limit:
        response = requests.get(drip(_body("text/html")), stream=True, timeout=5)
        assert response.status_code == 200
        response.close()
    assert limit._sockets == []
    assert threading.active_count() <= before + 2  # the slow server's two


def test_an_error_inside_the_limit_is_its_own():
    with pytest.raises(KeyError), fetch_deadline.within(5):
        raise KeyError("mine")


#: What needs no limit, each with why. A page cannot drip any of these.
NO_LIMIT = {
    "search/searxng_install.py": "a large install from a fixed address, shown as it goes",
    "ai/provider_http.py": "the model server the person chose; an answer takes as long as it takes",
    "ai/llama_client.py": "the built-in model on this computer; an answer takes as long as it takes",
    "ai/llama_process.py": "a process on this computer",
    "ai/captions.py": "a process on this computer",
    "ai/captions_process.py": "a process on this computer",
    "api/routes_bench.py": "this app, asked by itself",
    "__main__.py": "this app, asked by its launcher",
    "core/instance_lock.py": "this app, asked by a second one",
    "core/languagetool.py": "a process on this computer",
    "core/netbind.py": "the opener for this computer's own addresses",
    "core/privacy_http.py": "the pinned adapter; it sends nothing itself",
}


def test_every_fetcher_is_inside_a_limit():
    """A module that brings in a web client uses the helper, or is listed with why."""
    missing = []
    for path in sorted(SRC.rglob("*.py")):
        name = path.relative_to(SRC).as_posix()
        if name.startswith("vendor/") or name in NO_LIMIT:
            continue
        text = path.read_text(encoding="utf-8")
        if re.search(r"^\s*(import requests|import urllib\.request|from curl_cffi)\b", text, re.M) and "fetch_deadline." not in text:
            missing.append(name)
    assert missing == []
    assert [name for name in NO_LIMIT if not (SRC / name).is_file()] == []
