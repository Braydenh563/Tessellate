"""One-click llama-server (L-chat-873): the release file is the pin, the download is hash-checked, the process is managed."""

from __future__ import annotations

import hashlib
import io
import json
import sys
import tarfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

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


def _archive(libraries: bool = False) -> bytes:
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w:gz") as tar:
        data = FAKE.encode()
        info = tarfile.TarInfo("build/bin/llama-server")
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))
        if libraries:
            for name in ("build/bin/libllama.so.0.1", "build/bin/llama-cli", "elsewhere/libother.so"):
                info = tarfile.TarInfo(name)
                info.size = 3
                tar.addfile(info, io.BytesIO(b"lib"))
            link = tarfile.TarInfo("build/bin/libllama.so")
            link.type, link.linkname = tarfile.SYMTYPE, "libllama.so.0.1"
            tar.addfile(link)
    return raw.getvalue()


@pytest.fixture()
def served(tmp_path, monkeypatch):
    monkeypatch.setattr(llama_server, "folder", lambda: tmp_path / "ls")
    monkeypatch.setattr(llama_server, "SHIPPED", tmp_path / "no-pins.json")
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


def test_the_shipped_release_is_ready_on_the_sheet_and_a_named_one_takes_its_place(served, monkeypatch):
    """Two ways to the program: the release this version ships with, and one the person names, which wins."""
    blob, url, tmp_path = served
    own, shipped = "a" * 64, "b" * 64
    entry = {"url": "https://example.com/shipped.zip", "sha256": shipped, "size": 7, "unpack": "zip", "binary": "llama-server"}
    llama_server.SHIPPED.write_text(json.dumps({"assets": {platform_key(): {**entry, "version": "b9"}}}), encoding="utf-8")
    before = llama_server.status()
    assert (before["url"], before["sha256"], before["version"], before["size"]) == (entry["url"], shipped, "b9", 7)
    named = llama_server.set_release("https://example.com/own.tar.gz", own)
    assert (named["sha256"], named["version"], named["size"]) == (own, "", None)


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


def test_the_libraries_beside_the_program_come_with_it(tmp_path):
    """Current llama.cpp releases load their code from libraries: the program alone never started."""
    fetched = tmp_path / "llama.tar.gz"
    fetched.write_bytes(_archive(libraries=True))
    llama_server._unpack("tar", fetched, "llama-server", tmp_path / "bin")
    assert sorted(p.name for p in (tmp_path / "bin").iterdir()) == ["libllama.so", "libllama.so.0.1", "llama-server"]
    assert (tmp_path / "bin" / "libllama.so").read_bytes() == b"lib" and not (tmp_path / "bin" / "libllama.so").is_symlink()


def test_a_link_out_of_the_archive_brings_nothing(tmp_path):
    fetched = tmp_path / "llama.tar.gz"
    with tarfile.open(fetched, "w:gz") as tar:
        tar.addfile(tarfile.TarInfo("bin/llama-server"), io.BytesIO(b""))
        link = tarfile.TarInfo("bin/libllama.so")
        link.type, link.linkname = tarfile.SYMTYPE, "../../../../etc/hostname"
        tar.addfile(link)
    with pytest.raises(KeyError):
        llama_server._unpack("tar", fetched, "llama-server", tmp_path / "bin")
    assert not (tmp_path / "bin").exists()


def test_a_graphics_driver_it_falls_over_on_is_done_without(served, tmp_path, monkeypatch):
    blob, url, _ = served
    _pin(url, blob)
    llama_server.download()
    program = llama_server.binary_path()
    program.write_text(FAKE.replace("port = ", "assert sys.argv[-2:] == ['--device', 'none']\nport = ", 1), encoding="utf-8")
    model = tmp_path / "m.gguf"
    model.write_bytes(b"GGUF")
    assert llama_server.start(str(model), wait_seconds=20)["running"] is True


def test_every_computer_the_app_runs_on_has_a_pinned_release(monkeypatch):
    for name in ("windows-x86_64", "windows-arm64", "macos-arm64", "macos-x86_64", "linux-x86_64", "linux-aarch64"):
        monkeypatch.setattr(llama_server, "platform_key", lambda name=name: name)
        entry = llama_server._entry(llama_server.SHIPPED)
        assert entry and entry["version"] in entry["url"] and entry["url"].startswith("https://github.com/ggml-org/llama.cpp/")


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


def test_each_platform_is_pinned_to_the_newest_release_that_holds_its_file() -> None:
    """The release GitHub calls latest held one text file, and the newest programs none for Intel Macs (2026-12-26)."""
    import runpy

    script = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts" / "pin_llama_server.py"))

    def release(tag: str, endings: list[str]) -> dict:
        return {"tag_name": tag, "assets": [{"name": f"llama-{tag}-bin-{e}"} for e in endings]}

    files = script["FILES"]
    pointer = {"tag_name": "v1.2.0", "assets": [{"name": "nightly-tag.txt"}]}
    newest = release("b3", [e for p, e in files.items() if p != "macos-x86_64"])
    found = script["chosen"]([pointer, newest, release("b2", list(files.values())), release("b1", list(files.values()))])
    assert {p: tag for p, (tag, _) in found.items()} == {p: "b2" if p == "macos-x86_64" else "b3" for p in files}
    with pytest.raises(SystemExit, match="macos-x86_64"):
        script["chosen"]([pointer, newest])
