"""One-click llama-server (L-chat-873): the release file is the pin, the download is hash-checked, the process is managed."""

from __future__ import annotations

import hashlib
import io
import json
import sys
import tarfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from tessellate.ai import llama_server
from tessellate.core import egress
from tessellate.core.extra_downloads import platform_key
from tests._app_js import with_pieces

FAKE = f"""#!{sys.executable}
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
port = int(sys.argv[sys.argv.index("--port") + 1])
class H(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b"ok")
    def log_message(self, *a): pass
HTTPServer(("127.0.0.1", port), H).serve_forever()
"""


def _archive() -> bytes:
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w:gz") as tar:
        data = FAKE.encode()
        info = tarfile.TarInfo("build/bin/llama-server")
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))
    return raw.getvalue()


@pytest.fixture()
def served(tmp_path, monkeypatch):
    monkeypatch.setattr(llama_server, "folder", lambda: tmp_path / "ls")
    blob = _archive()

    class H(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            self.send_response(200)
            self.end_headers()
            self.wfile.write(blob)

        def log_message(self, *a):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield blob, f"http://127.0.0.1:{server.server_port}/llama.tar.gz", tmp_path
    server.shutdown()
    llama_server.stop()


def _pin(url, blob, sha=None):
    path = llama_server.manifest_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = {"url": url, "sha256": sha or hashlib.sha256(blob).hexdigest(), "size": len(blob), "unpack": "tar", "binary": "llama-server"}
    path.write_text(json.dumps({"version": "b1", "assets": {platform_key(): entry}}), encoding="utf-8")


def test_without_a_release_nothing_is_fetched_and_no_file_is_left_to_edit(served):
    with pytest.raises(llama_server.EngineError, match="address and SHA-256"):
        llama_server.download()
    assert not llama_server.manifest_path().exists() and llama_server.status()["pinned"] is False


def test_a_release_named_on_the_sheet_downloads_without_a_size(ai_client, served):
    blob, url, _ = served
    sha = hashlib.sha256(blob).hexdigest()
    named = ai_client.put("/models/llama-server/release", json={"url": url, "sha256": "sha256:" + sha.upper()})
    assert named.status_code == 200 and named.json()["pinned"] and named.json()["sha256"] == sha
    assert llama_server.download()["downloaded"]


def test_the_sheet_links_the_page_a_release_is_found_on():
    """The address and SHA-256 it asks for are on a page nothing on the sheet named: the server says where, the sheet links it."""
    assert llama_server.status()["releases"].endswith("/llama.cpp/releases")
    sheet = with_pieces("model-bench.js")
    assert "page.href = s.releases;" in sheet and "page.hidden = url.hidden" in sheet


def test_a_release_that_is_not_safe_is_refused(ai_client, served):
    for url, sha in (("http://example.com/x.zip", "0" * 64), ("https://example.com/x.zip", "abc")):
        refused = ai_client.put("/models/llama-server/release", json={"url": url, "sha256": sha})
        assert refused.status_code == 409
    assert not llama_server.manifest_path().exists()


def test_the_offline_lock_refuses_before_any_connection(served):
    blob, url, _ = served
    _pin(url, blob)
    egress.set_offline_lock(True)
    try:
        with pytest.raises(llama_server.EngineError, match="Offline lock"):
            llama_server.download()
    finally:
        egress.set_offline_lock(False)
    assert llama_server.status()["downloaded"] is False


def test_a_download_that_misses_its_hash_is_not_kept(served):
    blob, url, _ = served
    _pin(url, blob, sha="0" * 64)
    with pytest.raises(llama_server.EngineError, match="does not match"):
        llama_server.download()
    assert llama_server.status()["downloaded"] is False and not (llama_server.folder() / "download.part").exists()


def test_a_stop_part_way_through_unpacking_leaves_no_half_program(served, monkeypatch):
    """The name is only there with the whole program under it."""
    blob, url, _ = served
    _pin(url, blob)
    seen = []

    def stopped(path, mode):
        seen.append(llama_server.binary_path())
        raise OSError("stopped")

    monkeypatch.setattr(type(llama_server.folder()), "chmod", stopped)
    with pytest.raises(llama_server.EngineError):
        llama_server.download()
    assert seen == [None] and llama_server.status()["downloaded"] is False


def test_a_pinned_download_installs_starts_answers_and_stops(served, tmp_path):
    blob, url, _ = served
    _pin(url, blob)
    fetched = llama_server.download()
    assert fetched["downloaded"] is True
    model = tmp_path / "m.gguf"
    model.write_bytes(b"GGUF")
    with pytest.raises(llama_server.EngineError):
        llama_server.start("relative.gguf")
    up = llama_server.start(str(model), wait_seconds=20)
    healthy = llama_server._healthy(up["port"])
    assert up["running"] and up["port"] and healthy
    stopped = llama_server.stop()
    assert stopped["running"] is False
    removed = llama_server.remove()
    assert removed["downloaded"] is False


def test_the_health_probe_never_leaves_this_computer(monkeypatch):
    """A proxy in the environment, or an answer that redirects, sent the old `urlopen` probe elsewhere."""
    seen = []

    class Elsewhere(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            seen.append(self.path)
            self.send_response(200)
            self.end_headers()

        def log_message(self, *args):
            pass

    class Redirects(Elsewhere):
        def do_GET(self):  # noqa: N802
            self.send_response(302)
            self.send_header("Location", f"http://127.0.0.1:{elsewhere.server_port}/moved")
            self.end_headers()

    elsewhere = ThreadingHTTPServer(("127.0.0.1", 0), Elsewhere)
    engine = ThreadingHTTPServer(("127.0.0.1", 0), Redirects)
    for server in (elsewhere, engine):
        threading.Thread(target=server.serve_forever, daemon=True).start()
    for name in ("http_proxy", "HTTP_PROXY", "all_proxy", "ALL_PROXY"):
        monkeypatch.setenv(name, f"http://127.0.0.1:{elsewhere.server_port}")
    for name in ("no_proxy", "NO_PROXY"):
        monkeypatch.delenv(name, raising=False)
    try:
        assert llama_server._healthy(engine.server_port) is False
        assert llama_server._healthy(elsewhere.server_port) is True
    finally:
        for server in (elsewhere, engine):
            server.shutdown()
            server.server_close()
    assert seen == ["/health"], "only the probe asked of its own port, no proxied or redirected request"


def test_an_unsafe_pin_is_ignored(served):
    blob, _, _ = served
    _pin("http://example.com/x.tar.gz", blob)
    assert llama_server.pin() is None


def test_the_routes_report_and_refuse_plainly(ai_client, served):
    status = ai_client.get("/models/llama-server").json()
    refused = ai_client.post("/models/llama-server/download")
    stopped = ai_client.post("/models/llama-server/stop").json()
    assert status["downloaded"] is False and refused.status_code == 409 and "SHA-256" in refused.json()["detail"]
    assert stopped["running"] is False
